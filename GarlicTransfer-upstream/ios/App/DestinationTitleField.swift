import SwiftUI
import GarlicCore

@MainActor struct DestinationTitleField:View {
    @ObservedObject var model:Model
    @Binding var title:String
    var sourceTitle:String?=nil
    var strictRelated=false
    private var normalized:String {title.trimmingCharacters(in:.whitespacesAndNewlines).uppercased()}
    var body:some View {
        TextField("Title ID (PPSA12345)",text:$title)
            .textInputAutocapitalization(.characters).autocorrectionDisabled()
            .disabled(model.busy)
        if SaveOwner.validTitle(normalized) {
            Text(GameTitles.name(normalized)+" ("+normalized+")")
                .garlicFont(.caption).foregroundStyle(.secondary)
        } else if !normalized.isEmpty {
            Text("Use PPSA followed by five digits.").garlicFont(.caption).foregroundStyle(.orange)
        }
        NavigationLink {
            DestinationGamePicker(title:$title,console:model.destinationConsoleTitles,downloaded:model.destinationDownloadedTitles,sourceTitle:sourceTitle,strictRelated:strictRelated)
        } label:{
            Label("Choose from PS5 games",systemImage:"gamecontroller")
        }.disabled(model.busy)
    }
}

@MainActor private struct DestinationGamePicker:View {
    @Binding var title:String
    let console:[String]
    let downloaded:[String]
    var sourceTitle:String?=nil
    var strictRelated=false
    @State private var showAll=false
    @Environment(\.dismiss) private var dismiss
    @State private var search=""
    private func allowed(_ ids:[String])->[String] {
        guard let sourceTitle else{return strictRelated ? [] : ids}
        if showAll {return strictRelated ? DestinationTitles.normalized(ids).filter{$0 != sourceTitle} : ids}
        if strictRelated {
            return DestinationTitles.normalized(ids).filter {
                let match=GameTitles.regionMatch($0,source:sourceTitle)
                return match == .matching || match == .review || match == .unverified
            }
        }
        return DestinationTitles.related(ids,source:sourceTitle,index:GameTitles.index)
    }
    private var visibleConsole:[String] {DestinationTitles.matching(allowed(console),query:search,index:GameTitles.index)}
    private var visibleDownloaded:[String] {
        DestinationTitles.matching(allowed(DestinationTitles.localOnly(console:console,downloaded:downloaded)),query:search,index:GameTitles.index)
    }
    var body:some View {
        List {
            if sourceTitle != nil {
                Section {
                    Toggle("Show all games",isOn:$showAll)
                    Text("Matching game names are suggestions only. Verify the destination version.").garlicFont(.caption).foregroundStyle(.secondary)
                }
            }
            if !visibleConsole.isEmpty {
                Section("Last browsed PS5 save list") {
                    ForEach(visibleConsole,id:\.self){id in gameRow(id)}
                }
            }
            if !visibleDownloaded.isEmpty {
                Section("Downloaded PS5 originals") {
                    ForEach(visibleDownloaded,id:\.self){id in gameRow(id)}
                }
            }
            if visibleConsole.isEmpty && visibleDownloaded.isEmpty {
                Section {
                    Text(LocalizedStringKey(console.isEmpty && downloaded.isEmpty ? "Browse saves on your PS5 once to populate this list, or enter a Title ID manually." : "No matching games.")).foregroundStyle(.secondary)
                }
            }
            Section {
                Text("This is a saved list of games with PS5 saves, not a live list of installed games. Verify the destination region and account before transferring.").garlicFont(.caption).foregroundStyle(.secondary)
            }
        }.navigationTitle("Destination game")
            .navigationBarTitleDisplayMode(.inline)
            .privacySearchable(text:$search,prompt:"Game name or PPSA ID")
    }
    private func gameRow(_ id:String)->some View {
        Button {
            title=id
            dismiss()
        } label:{
            HStack {
                VStack(alignment:.leading,spacing:4) {
                    Text(GameTitles.name(id)).foregroundStyle(.primary)
                    Text(id).font(.caption.monospaced()).foregroundStyle(.secondary)
                }
                Spacer()
                if title.trimmingCharacters(in:.whitespacesAndNewlines).uppercased()==id {
                    Image(systemName:"checkmark").foregroundStyle(Color.accentColor).accessibilityHidden(true)
                }
            }.frame(minHeight:44).contentShape(Rectangle())
        }.buttonStyle(.plain)
            .accessibilityAddTraits(title.trimmingCharacters(in:.whitespacesAndNewlines).uppercased()==id ? .isSelected : [])
    }
}
