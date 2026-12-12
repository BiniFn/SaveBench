import Foundation

public enum GameCoverIndex {
    public static func trustedURL(_ raw:String)->URL? {
        guard let url=URL(string:raw),url.scheme=="https",url.host?.lowercased()=="image.api.playstation.com",
              url.user==nil,url.password==nil,url.fragment==nil,
              url.port==nil || url.port==443,
              url.path.hasPrefix("/vulcan/") else{return nil}
        return url
    }
    public static func decode(_ data:Data)->[String:URL] {
        guard data.count<=4*1024*1024,
              let values=try? JSONDecoder().decode([String:String].self,from:data) else{return [:]}
        var result:[String:URL]=[:]
        for (id,value) in values {
            guard let key=SaveGameGrouping.titleID(id),key==id,let url=trustedURL(value) else{continue}
            result[key]=url
        }
        return result
    }
}


/// Resolve cover art from an exact store concept, never by fuzzy title match
/// or by choosing arbitrary media from a product gallery.
public enum GameCoverCatalog {
    public struct Title:Codable,Sendable {
        public let concept:String
        public let name:String
        public let locale:String
        public let cover:String?
        public var fallbackCover:URL? {cover.flatMap(GameCoverIndex.trustedURL)}
    }
    public static func decode(_ data:Data)->[String:Title] {
        guard data.count<=8*1024*1024,let values=try? JSONDecoder().decode([String:Title].self,from:data) else{return [:]}
        return values.filter {id,title in
            SaveGameGrouping.titleID(id)==id &&
            title.concept.range(of:"^[0-9]{1,15}$",options:.regularExpression) != nil &&
            !title.name.isEmpty && title.name.utf8.count<=1200 &&
            ["en-US","en-GB","ja-JP","en-HK","ko-KR"].contains(title.locale)
        }
    }
    /// Exact concept lookup returns the concept's own media, rather than
    /// relying on title search results or their ordering.
    public static func conceptCoverCandidates(_ data:Data,concept:String)->[URL] {
        struct Response:Decodable {
            struct Payload:Decodable {
                struct Concept:Decodable {
                    struct Media:Decodable {let role:String?;let type:String?;let url:String?}
                    let id:String?
                    let media:[Media]?
                }
                let conceptRetrieve:Concept?
            }
            let data:Payload?
        }
        guard data.count<=2*1024*1024,
              let response=try? JSONDecoder().decode(Response.self,from:data),
              let item=response.data?.conceptRetrieve,
              item.id==nil || item.id==concept,let media=item.media else{return []}
        var result:[URL]=[]
        for role in ["PORTRAIT_BANNER","MASTER"] {
            for image in media where image.role==role && (image.type==nil || image.type=="IMAGE") {
                if let raw=image.url,let url=GameCoverIndex.trustedURL(raw),!result.contains(url) {result.append(url)}
            }
        }
        return result
    }
    public static func selectCover(_ data:Data,concept:String)->URL? { coverCandidates(data,concept:concept).first }
    public static func coverCandidates(_ data:Data,concept:String)->[URL] {
        struct Response:Decodable {
            struct Payload:Decodable {
                struct Search:Decodable {
                    struct Item:Decodable {
                        struct Media:Decodable {let role:String?;let type:String?;let url:String?}
                        let id:String?
                        let __typename:String?
                        let media:[Media]?
                    }
                    let results:[Item]
                }
                let universalSearch:Search
            }
            let data:Payload
        }
        guard data.count<=2*1024*1024,
              let response=try? JSONDecoder().decode(Response.self,from:data),
              let item=response.data.universalSearch.results.first(where:{$0.id==concept && $0.__typename=="Concept"}),
              let media=item.media else{return []}
        // Portrait box cover first; square primary key art is also valid.
        // Never select a screenshot, background or generic image.
        var result:[URL]=[]
        for role in ["PORTRAIT_BANNER","MASTER"] {
            for image in media where image.role==role && image.type=="IMAGE" {
                if let raw=image.url,let url=GameCoverIndex.trustedURL(raw),!result.contains(url) {result.append(url)}
            }
        }
        return result
    }
}
