import SwiftUI
import UIKit
import ImageIO
import GarlicCore

private final class CoverRedirectPolicy:NSObject,URLSessionTaskDelegate,@unchecked Sendable {
    func urlSession(_ session:URLSession,task:URLSessionTask,willPerformHTTPRedirection response:HTTPURLResponse,newRequest request:URLRequest,completionHandler:@escaping @Sendable (URLRequest?)->Void) {
        // Only follow image-to-image HTTPS redirects within the trusted CDN.
        // Never follow Store API redirects or send requests to another host.
        guard let original=task.originalRequest?.url,
              GameCoverIndex.trustedURL(original.absoluteString) != nil,
              let destination=request.url,
              GameCoverIndex.trustedURL(destination.absoluteString) != nil else {
            completionHandler(nil)
            return
        }
        completionHandler(request)
    }
}
private actor GameCoverCache {
    static let shared=GameCoverCache()
    private let titles=GameTitles.coverCatalogue
    // Do not reuse the old generic artwork cache.
    private let folder=FileManager.default.urls(for:.cachesDirectory,in:.userDomainMask)[0].appendingPathComponent("GameCoverThumbnails-v5",isDirectory:true)
    private var requests:[String:Task<Data?,Never>]=[:]
    private var retryAfter:[String:Date]=[:]
    private static let imageByteLimit=12*1024*1024
    private let session:URLSession={
        let config=URLSessionConfiguration.ephemeral
        config.timeoutIntervalForRequest=10;config.timeoutIntervalForResource=20
        config.httpCookieStorage=nil;config.urlCredentialStorage=nil
        config.urlCache=nil;config.httpShouldSetCookies=false;config.httpMaximumConnectionsPerHost=3
        return URLSession(configuration:config,delegate:CoverRedirectPolicy(),delegateQueue:nil)
    }()
    func thumbnail(_ id:String) async ->Data? {
        guard let titleID=SaveGameGrouping.titleID(id),let title=titles[titleID] else{return nil}
        let key=title.concept+"-"+title.locale
        let file=folder.appendingPathComponent(key+".jpg")
        if let size=try? file.resourceValues(forKeys:[.fileSizeKey]).fileSize,
           size>0,size<=256*1024,let bytes=try? Data(contentsOf:file),
           CGImageSourceCreateWithData(bytes as CFData,nil) != nil {
            try? FileManager.default.setAttributes([.modificationDate:Date()],ofItemAtPath:file.path)
            return bytes
        }
        if let pending=requests[key]{return await pending.value}
        if let until=retryAfter[key],until>Date(){return nil}
        let client=session
        let pending=Task<Data?,Never>{
                var candidates=(try? await Self.resolveCover(title,client:client)) ?? []
                if let fallback=title.fallbackCover,!candidates.contains(fallback) {candidates.append(fallback)}
                for url in candidates {
                    if let thumbnail=try? await Self.fetchImage(url,client:client) {return thumbnail}
                }
                return nil
        }
        requests[key]=pending
        let bytes=await pending.value
        requests[key]=nil
        if let bytes {
            try? FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
            try? bytes.write(to:file,options:.atomic)
            prune()
            retryAfter[key]=nil
        } else {
            retryAfter[key]=Date().addingTimeInterval(15)
        }
        return bytes
    }
    private static func fetchImage(_ url:URL,client:URLSession)async throws->Data? {
                var request=URLRequest(url:url);request.cachePolicy = .reloadIgnoringLocalCacheData
                request.setValue("image/*",forHTTPHeaderField:"Accept")
                let (stream,response)=try await client.bytes(for:request)
                guard let http=response as? HTTPURLResponse,http.statusCode==200,
                      let finalURL=http.url,GameCoverIndex.trustedURL(finalURL.absoluteString) != nil,
                      response.expectedContentLength<=Int64(imageByteLimit) else{return nil}
                // Some valid CDN images use a generic content type. The image
                // decoder, rather than the server MIME header, validates bytes.
                var bytes=Data()
                for try await byte in stream {
                    guard bytes.count<imageByteLimit else{return nil}
                    bytes.append(byte)
                }
                guard let source=CGImageSourceCreateWithData(bytes as CFData,nil),
                      let properties=CGImageSourceCopyPropertiesAtIndex(source,0,nil) as? [CFString:Any],
                      let width=properties[kCGImagePropertyPixelWidth] as? Int,
                      let height=properties[kCGImagePropertyPixelHeight] as? Int,
                      width>0,height>0,width<=8192,height<=8192,width*height<=32*1024*1024,Double(width)/Double(height)<=1.15,
                      let image=CGImageSourceCreateThumbnailAtIndex(source,0,[
                        kCGImageSourceCreateThumbnailFromImageAlways:true,
                        kCGImageSourceThumbnailMaxPixelSize:192,
                        kCGImageSourceCreateThumbnailWithTransform:true
                      ] as CFDictionary) else{return nil}
                let out=NSMutableData()
                guard let writer=CGImageDestinationCreateWithData(out,"public.jpeg" as CFString,1,nil) else{return nil}
                CGImageDestinationAddImage(writer,image,[kCGImageDestinationLossyCompressionQuality:0.85] as CFDictionary)
                guard CGImageDestinationFinalize(writer),out.length<=256*1024 else{return nil}
                return out as Data
    }
    /// Request the exact store concept's own media rather than search by name.
    /// No account ID, save data, PSN login or worker credentials are sent.
    private static func resolveCover(_ title:GameCoverCatalog.Title,client:URLSession)async throws->[URL] {
        let variables=["conceptId":title.concept]
        let extensions:[String:Any]=["persistedQuery":["version":1,"sha256Hash":"cc90404ac049d935afbd9968aef523da2b6723abfb9d586e5f77ebf7c5289006"]]
        var components=URLComponents(string:"https://web.np.playstation.com/api/graphql/v1/op")!
        components.queryItems=[
            .init(name:"operationName",value:"metGetConceptById"),
            .init(name:"variables",value:String(decoding:try JSONSerialization.data(withJSONObject:variables),as:UTF8.self)),
            .init(name:"extensions",value:String(decoding:try JSONSerialization.data(withJSONObject:extensions),as:UTF8.self))
        ]
        guard let url=components.url else{return []}
        var request=URLRequest(url:url)
        request.setValue("application/json",forHTTPHeaderField:"Accept")
        request.setValue("application/json",forHTTPHeaderField:"Content-Type")
        request.setValue("https://store.playstation.com",forHTTPHeaderField:"Origin")
        request.setValue("https://store.playstation.com/",forHTTPHeaderField:"Referer")
        request.setValue(title.locale,forHTTPHeaderField:"X-PSN-Store-Locale-Override")
        let (stream,response)=try await client.bytes(for:request)
        guard let http=response as? HTTPURLResponse,http.statusCode==200,
              response.expectedContentLength<=2*1024*1024 else{return []}
        var bytes=Data()
        for try await byte in stream {
            guard bytes.count<2*1024*1024 else{return []}
            bytes.append(byte)
        }
        return GameCoverCatalog.conceptCoverCandidates(bytes,concept:title.concept)
    }
    private func prune() {
        let fm=FileManager.default
        guard let files=try? fm.contentsOfDirectory(at:folder,includingPropertiesForKeys:[.contentModificationDateKey,.fileSizeKey],options:.skipsHiddenFiles) else{return}
        let entries=files.compactMap { file -> (URL,Date,Int)? in
            guard let values=try? file.resourceValues(forKeys:[.contentModificationDateKey,.fileSizeKey]),let size=values.fileSize else{return nil}
            return (file,values.contentModificationDate ?? .distantPast,size)
        }.sorted{$0.1<$1.1}
        var total=entries.reduce(0){$0+$1.2},count=entries.count
        for entry in entries where total>24*1024*1024 || count>400 {
            if (try? fm.removeItem(at:entry.0)) != nil {total-=entry.2;count-=1}
        }
    }
}
struct GameCoverThumbnail:View {
    let titleID:String
    let accent:Color
    let enabled:Bool
    var width:CGFloat = 44
    var height:CGFloat = 64
    @State private var bytes:Data?
    var body:some View {
        ZStack {
            if enabled,let bytes,let image=UIImage(data:bytes) {
                Image(uiImage:image)
                    .resizable()
                    .scaledToFill()
                    .frame(width:width,height:height)
                    .clipped()
            } else {
                RoundedRectangle(cornerRadius:8).fill(accent.opacity(0.12))
                Image(systemName:"gamecontroller.fill").font(.system(size:20)).foregroundStyle(accent)
            }
        }.frame(width:width,height:height).clipShape(RoundedRectangle(cornerRadius:8))
            .accessibilityHidden(true)
            .task(id:titleID+String(enabled)) {
                bytes=nil
                guard enabled else{return}
                for attempt in 0..<2 {
                    let result=await GameCoverCache.shared.thumbnail(titleID)
                    guard !Task.isCancelled else{return}
                    bytes=result
                    if result != nil || attempt==1 {break}
                    try? await Task.sleep(for:.seconds(16))
                    if Task.isCancelled {return}
                }
            }
    }
}
