import Foundation

public enum DestinationTitles {
    public static func normalized(_ ids:[String])->[String] {
        let valid=ids.map{$0.trimmingCharacters(in:.whitespacesAndNewlines).uppercased()}.filter{SaveOwner.validTitle($0)}
        return Array(Set(valid)).sorted()
    }
    public static func localOnly(console:[String],downloaded:[String])->[String] {
        let known=Set(normalized(console))
        return normalized(downloaded).filter{!known.contains($0)}
    }
    /// Exact catalog names are suggestions, not proof of save compatibility.
    public static func related(_ ids:[String],source:String,index:GameTitleIndex)->[String] {
        guard let name=index.name(for:source) else{return []}
        return normalized(ids).filter { id in
            guard id != source,let other=index.name(for:id) else{return false}
            return name.compare(other,options:[.caseInsensitive,.diacriticInsensitive]) == .orderedSame
        }
    }
    public static func isRelatedDestination(_ id:String,source:String,index:GameTitleIndex)->Bool {
        related([id],source:source,index:index).contains(id)
    }
    public enum RegionMatch:Equatable,Sendable {
        case invalid, differentGame, matching, review, unverified
        public func allowsConversion(confirmed:Bool)->Bool {
            switch self {
            case .invalid:return false
            case .matching:return true
            case .differentGame,.review,.unverified:return confirmed
            }
        }
    }
    /// Store concepts may include bonus applications and editions. A matching
    /// concept is useful evidence but never proof of save compatibility.
    public static func regionMatch(_ id:String,source:String,index:GameTitleIndex,concepts:[String:GameCoverCatalog.Title])->RegionMatch {
        guard SaveOwner.validTitle(id),SaveOwner.validTitle(source),id != source else{return .invalid}
        let sourceName=index.name(for:source),destinationName=index.name(for:id)
        let sourceConcept=concepts[source]?.concept,destinationConcept=concepts[id]?.concept
        let nonGamePattern = #"(?i)\b(soundtrack|art\s*book|bonus\s*content|demo|trial)\b|サウンドトラック|アートブック|ボーナスコンテンツ|体験版|原声带|试玩版|美术设定集"#
        if let name=destinationName,name.range(of:nonGamePattern,options:.regularExpression) != nil {return .differentGame}
        let sameName=isRelatedDestination(id,source:source,index:index)
        if let sourceConcept,let destinationConcept {
            if sourceConcept==destinationConcept {return sameName ? .matching : .review}
            return sameName ? .review : .differentGame
        }
        if sameName {return .matching}
        // With incomplete metadata, don't infer that localized names refer
        // to different games. Ask the user to verify the destination ID.
        if sourceName != nil || destinationName != nil {return .unverified}
        return .unverified
    }
    public static func matching(_ ids:[String],query:String,index:GameTitleIndex)->[String] {
        let visible=normalized(ids).filter{index.matches(query:query,values:[$0,index.name(for:$0) ?? "Unknown game"])}
        return visible.sorted { lhs,rhs in
            let order=(index.name(for:lhs) ?? "Unknown game").localizedStandardCompare(index.name(for:rhs) ?? "Unknown game")
            return order == .orderedSame ? lhs<rhs : order == .orderedAscending
        }
    }
}
