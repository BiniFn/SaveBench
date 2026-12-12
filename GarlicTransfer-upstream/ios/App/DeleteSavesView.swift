import SwiftUI
import GarlicCore

@MainActor struct DeleteSavesView:View {
    @Environment(\.garlicScreenPalette) private var palette
    @AppStorage("privacyMode") private var privacyMode=false
    @ObservedObject var model:Model
    private struct DeletionRequest:Identifiable {
        let id=UUID()
        let ids:Set<UUID>
        let all:Bool
        var category:String?=nil
    }
    @State private var request:DeletionRequest?
    @State private var selected:Set<UUID>=[]
    @State private var selecting=false
    @State private var search=""
    @State private var deletionStatus=""
    @State private var rowFrames:[UUID:CGRect]=[:]
    @State private var dragAnchor:UUID?
    @State private var dragPoint:CGPoint?
    @State private var dragBase:Set<UUID>=[]
    @State private var dragAdding=true
    @State private var scrollTask:Task<Void,Never>?
    @State private var listFrame:CGRect = .zero
    private struct RowFramesKey:PreferenceKey {
        static let defaultValue:[UUID:CGRect]=[:]
        static func reduce(value:inout [UUID:CGRect],nextValue:()->[UUID:CGRect]) {
            value.merge(nextValue(),uniquingKeysWith:{_,new in new})
        }
    }
    private func matches(_ name:String)->Bool {
        let query=search.trimmingCharacters(in:.whitespacesAndNewlines)
        return query.isEmpty || name.localizedCaseInsensitiveContains(query)
    }
    private var originals:[DownloadedFile] {model.downloadedFiles.filter{matches($0.gameName+" "+$0.title+" "+$0.name)}}
    private var completed:[Item] {model.items.filter{$0.phase=="done" && matches($0.filename)}}
    private var orderedIDs:[UUID] {
        originals.map(\.id)+GarlicCore.Operation.allCases.flatMap{op in completed.filter{$0.operation==op}.map(\.id)}
    }
    private var visibleIDs:Set<UUID> {Set(orderedIDs).intersection(allIDs)}
    private var originalIDs:Set<UUID> {Set(model.downloadedFiles.map(\.id)).intersection(allIDs)}
    private func resultIDs(_ op:GarlicCore.Operation)->Set<UUID> {
        Set(model.items.filter{$0.phase=="done" && $0.operation==op}.map(\.id)).intersection(allIDs)
    }
    private func categoryDelete(_ ids:Set<UUID>,category:String)->some View {
        Button(role:.destructive){request=DeletionRequest(ids:ids,all:false,category:category)} label:{
            Label("Delete all (\(ids.count))",systemImage:"trash")
        }.disabled(ids.isEmpty || !model.canManageSaves)
    }
    private func updateRange(to target:UUID) {
        guard let anchor=dragAnchor,let a=orderedIDs.firstIndex(of:anchor),let b=orderedIDs.firstIndex(of:target) else{return}
        let range=Set(orderedIDs[min(a,b)...max(a,b)]).intersection(allIDs)
        selected=dragAdding ? dragBase.union(range) : dragBase.subtracting(range)
    }
    private func updateDrag(at point:CGPoint,anchor:UUID) {
        guard selecting,model.canDeleteSave(anchor) else{return}
        if dragAnchor==nil {
            dragAnchor=anchor;dragBase=selected;dragAdding = !selected.contains(anchor)
            updateRange(to:anchor)
        }
        dragPoint=point
        let visible=rowFrames.filter{$0.value.intersects(listFrame) && allIDs.contains($0.key)}
        if let target=visible.min(by:{abs($0.value.midY-point.y)<abs($1.value.midY-point.y)})?.key {
            updateRange(to:target)
        }
    }
    private func finishDrag() {
        dragAnchor=nil;dragPoint=nil;scrollTask?.cancel();scrollTask=nil
    }
    private func beginAutoScroll(_ proxy:ScrollViewProxy) {
        guard scrollTask==nil else{return}
        scrollTask=Task { @MainActor in
            while !Task.isCancelled {
                try? await Task.sleep(for:.milliseconds(180))
                guard !Task.isCancelled,let point=dragPoint,dragAnchor != nil else{break}
                let direction=point.y>listFrame.maxY-60 ? 1 : (point.y<listFrame.minY+60 ? -1 : 0)
                guard direction != 0 else{continue}
                let visible=orderedIDs.filter{ id in
                    rowFrames[id]?.intersects(listFrame)==true
                }
                guard let edge=direction>0 ? visible.last : visible.first,
                      let index=orderedIDs.firstIndex(of:edge) else{continue}
                let next=index+direction
                guard orderedIDs.indices.contains(next) else{continue}
                let target=orderedIDs[next]
                updateRange(to:target)
                proxy.scrollTo(target,anchor:direction>0 ? .bottom : .top)
            }
        }
    }
    private var allIDs:Set<UUID> {model.deletableSaveIDs}
    private var validSelection:Set<UUID> {selected.intersection(allIDs)}
    var body:some View {
        scrollingList
            .privacySearchable(text:$search,prompt:"Find a local save")
            .navigationTitle("Delete Saves")
            .toolbar { selectionToolbar }
            .onChange(of:allIDs){_,ids in selected.formIntersection(ids)}
            .confirmationDialog(LocalizedStringKey(confirmationTitle),isPresented:requestPresented,titleVisibility:.visible,presenting:request) { chosen in
                deletionActions(chosen)
            } message: { chosen in
                Text(confirmationMessage(chosen))
            }
    }
    private var confirmationTitle:String {
        if request?.all == true {return "Delete all local saves?"}
        if request?.category != nil {return "Delete all in this category?"}
        return "Delete selected saves?"
    }
    private var requestPresented:Binding<Bool> {
        Binding(get:{request != nil},set:{if !$0 {request=nil}})
    }
    private func confirmationMessage(_ chosen:DeletionRequest)->String {
        let category=chosen.category.map{$0+": "+String(chosen.ids.count)+"\n"} ?? ""
        return category+model.deletionDescription(chosen.ids)
    }
    @ViewBuilder private func deletionActions(_ chosen:DeletionRequest)->some View {
        Button(LocalizedStringKey(chosen.all || chosen.category != nil ? "Delete All Saves" : "Delete saves and linked results"),role:.destructive) {
            request=nil
            Task {
                await model.deleteLocalSaves(chosen.ids)
                deletionStatus=model.status
                selected.formIntersection(model.deletableSaveIDs)
            }
        }
        Button("Cancel",role:.cancel){request=nil}
    }
    @ToolbarContentBuilder private var selectionToolbar:some ToolbarContent {
        ToolbarItem(placement:.topBarTrailing) {
            Button(LocalizedStringKey(selecting ? "Done" : "Select")) {
                selecting.toggle()
                if !selecting {finishDrag();selected=[]}
            }.disabled(!selecting && (allIDs.isEmpty || !model.canManageSaves))
        }
    }
    private var scrollingList:some View {
        ScrollViewReader {proxy in
            saveList
                .background {listGeometry}
                .onPreferenceChange(RowFramesKey.self){frames in rowFrames=frames}
                .onChange(of:dragAnchor){_,anchor in
                    if anchor != nil {beginAutoScroll(proxy)} else {scrollTask?.cancel();scrollTask=nil}
                }
                .onDisappear{finishDrag()}
        }
    }
    private var listGeometry:some View {
        GeometryReader {geometry in
            Color.clear
                .onAppear{listFrame=geometry.frame(in:.global)}
                .onChange(of:geometry.frame(in:.global)){_,frame in listFrame=frame}
        }
    }
    private var saveList:some View {
        List {
            Group {
                managementSection
                if originals.isEmpty && completed.isEmpty {
                    Section {Text("No matching local saves.").foregroundStyle(.secondary)}
                }
                originalSection
                ForEach(GarlicCore.Operation.allCases,id:\.self){operation in
                    resultSection(operation)
                }
            }.listRowBackground(palette.card)
        }.garlicListBackground(palette.background)
    }
    private var managementSection:some View {
        Section {
            Text("Delete local saves, linked results and matching GarlicTransfer Files copies. PS5 saves and separate exports are kept.").garlicFont(.caption).foregroundStyle(.secondary)
            if !deletionStatus.isEmpty {
                Text(model.localized(privacyMode ? "Hidden in Privacy mode" : deletionStatus)).garlicFont(.caption).textSelection(.enabled)
            }
            if !model.canManageSaves {
                Text("Wait for active work to finish or check queue availability before deleting.").garlicFont(.caption).foregroundStyle(.secondary)
            }
            if selecting {selectionActions}
            Button(role:.destructive) {request=DeletionRequest(ids:allIDs,all:true)} label:{
                Label("Delete All Saves (\(allIDs.count))",systemImage:"trash").foregroundStyle(Color.red)
            }.disabled(allIDs.isEmpty || !model.canManageSaves)
            Text("Delete All includes every downloaded original and completed result, even those hidden by search. Unlinked unfinished jobs are kept.").garlicFont(.caption).foregroundStyle(.secondary)
        }
    }
    @ViewBuilder private var selectionActions:some View {
        Text("\(validSelection.count) selected").garlicFont(.subheadline,weight:.semibold)
        Text("Hold a selection circle and drag to select more saves.").garlicFont(.caption).foregroundStyle(.secondary)
        Button(LocalizedStringKey(visibleIDs.isSubset(of:validSelection) ? "Deselect visible" : "Select all visible")) {
            if visibleIDs.isSubset(of:validSelection) {selected.subtract(visibleIDs)} else {selected.formUnion(visibleIDs)}
        }.disabled(visibleIDs.isEmpty || !model.canManageSaves)
        Button("Delete selected (\(validSelection.count))",role:.destructive) {
            request=DeletionRequest(ids:validSelection,all:false)
        }.disabled(validSelection.isEmpty || !model.canManageSaves)
    }
    @ViewBuilder private var originalSection:some View {
        if !originals.isEmpty || !originalIDs.isEmpty {
            Section("Downloaded originals") {
                categoryDelete(originalIDs,category:model.localized("Downloaded originals"))
                ForEach(originals){file in
                    row(id:file.id,title:file.gameName,detail:file.title+" · "+file.name)
                }
            }
        }
    }
    @ViewBuilder private func resultSection(_ operation:GarlicCore.Operation)->some View {
        let results=completed.filter{$0.operation==operation}
        let ids=resultIDs(operation)
        if !results.isEmpty || !ids.isEmpty {
            Section(LocalizedStringKey(operation.rawValue.capitalized+" results")) {
                categoryDelete(ids,category:model.localized(operation.rawValue.capitalized+" results"))
                ForEach(results){item in
                    row(id:item.id,title:item.filename,detail:nil)
                }
            }
        }
    }
    private func selectionGesture(_ id:UUID)->some Gesture {
        LongPressGesture(minimumDuration:0.25)
            .sequenced(before:DragGesture(minimumDistance:0,coordinateSpace:.global))
            .onChanged{value in
                if case .second(true,let drag)=value {
                    if let point=drag?.location {updateDrag(at:point,anchor:id)}
                    else if let frame=rowFrames[id] {updateDrag(at:CGPoint(x:frame.midX,y:frame.midY),anchor:id)}
                }
            }
            .onEnded{_ in finishDrag()}
    }
    private func row(id:UUID,title:String,detail:String?)->some View {
        HStack {
            if selecting {
                Button {
                    if selected.contains(id) {selected.remove(id)} else {selected.insert(id)}
                } label:{
                    HStack(alignment:.center,spacing:12) {
                        Image(systemName:selected.contains(id) ? "checkmark.circle.fill" : "circle")
                            .foregroundStyle(selected.contains(id) ? Color.accentColor : Color.secondary)
                            .frame(width:36,height:36).contentShape(Rectangle())
                            .highPriorityGesture(selectionGesture(id))
                        rowText(id:id,title:title,detail:detail)
                        Spacer()
                    }.contentShape(Rectangle())
                }.buttonStyle(.plain).disabled(!model.canDeleteSave(id))
                    .accessibilityAddTraits(selected.contains(id) ? .isSelected : [])
            } else {
                rowText(id:id,title:title,detail:detail)
                Spacer()
                Button(role:.destructive){request=DeletionRequest(ids:[id],all:false)} label:{
                    Image(systemName:"trash").foregroundStyle(Color.red)
                }.buttonStyle(.borderless).disabled(!model.canDeleteSave(id))
                    .accessibilityLabel(Text(model.localized("Delete")+" "+title))
            }
        }
        .id(id)
        .background {GeometryReader{geometry in
            Color.clear.preference(key:RowFramesKey.self,value:[id:geometry.frame(in:.global)])
        }}
    }
    private func rowText(id:UUID,title:String,detail:String?)->some View {
        VStack(alignment:.leading,spacing:4) {
            Text(title).garlicFont(.subheadline,weight:.medium)
            if let detail {Text(detail).garlicFont(.caption).foregroundStyle(.secondary)}
            let count=model.linkedSaveIDs(id).count
            if count>0 {Text("\(count) linked result(s) or jobs").garlicFont(.caption).foregroundStyle(.secondary)}
        }
    }
}
