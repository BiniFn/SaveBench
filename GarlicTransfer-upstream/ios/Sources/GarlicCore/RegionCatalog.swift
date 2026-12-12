import Foundation

/// Regional catalogue metadata is a suggestion, never proof of save compatibility.
public struct RegionCatalog: Sendable {
    public enum Region: String, CaseIterable, Sendable {
        case us = "US", eu = "EU", jp = "JP", asia = "AS", kr = "KR"
        public var flag: String {
            switch self {
            case .us: return "🇺🇸"
            case .eu: return "🇪🇺"
            case .jp: return "🇯🇵"
            case .asia: return "🌏"
            case .kr: return "🇰🇷"
            }
        }
        public var label: String {
            switch self {
            case .us: return "North America"
            case .eu: return "Europe"
            case .jp: return "Japan"
            case .asia: return "Asia"
            case .kr: return "Korea"
            }
        }
    }
    public struct Entry: Identifiable, Equatable, Sendable {
        public let id: String
        public let concept: Int
        public let region: Region
        public let name: String
        /// Storefronts independently verified to list this exact PPSA.
        public let storefronts: [Region]
        public var displayRegions: [Region] { Region.allCases.filter { $0 == region || storefronts.contains($0) } }
    }
    private let entries: [String: Entry]
    private let byConcept: [Int: [Entry]]

    public init(tsv: String, storefrontTSV: String = "") {
        var verified: [String: Set<Region>] = [:]
        for line in storefrontTSV.split(whereSeparator: \.isNewline) {
            let fields = line.split(separator: "\t", omittingEmptySubsequences: false)
            guard fields.count == 2, SaveOwner.validTitle(String(fields[0])) else { continue }
            let regions = fields[1].split(separator: ",").compactMap { Region(rawValue: String($0)) }
            verified[String(fields[0]), default: []].formUnion(regions)
        }
        var result: [String: Entry] = [:]
        var ambiguous = Set<String>()
        for line in tsv.split(whereSeparator: \.isNewline) {
            let fields = line.split(separator: "\t", maxSplits: 3, omittingEmptySubsequences: false)
            guard fields.count == 4, SaveOwner.validTitle(String(fields[0])),
                  let concept = Int(fields[1]), concept > 0,
                  let region = Region(rawValue: String(fields[2])),
                  !fields[3].trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { continue }
            let id = String(fields[0])
            let storefronts = Region.allCases.filter { verified[id]?.contains($0) == true }
            let entry = Entry(id: id, concept: concept, region: region, name: String(fields[3]), storefronts: storefronts)
            if let previous = result[entry.id], previous != entry { ambiguous.insert(entry.id) }
            else { result[entry.id] = entry }
        }
        for id in ambiguous { result.removeValue(forKey: id) }
        entries = result
        byConcept = Dictionary(grouping: result.values, by: \.concept)
    }

    public func entry(for id: String) -> Entry? {
        entries[id.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()]
    }

    public func alternatives(for source: String) -> [Entry] {
        guard let original = entry(for: source) else { return [] }
        return (byConcept[original.concept] ?? []).filter { $0.id != original.id }.sorted {
            if $0.region == $1.region { return $0.id < $1.id }
            let order = Region.allCases
            return order.firstIndex(of: $0.region)! < order.firstIndex(of: $1.region)!
        }
    }
}
