import SwiftUI
import UIKit

enum AppFontChoice {
    static let theme="theme"
    static let system="system"
    static let rounded="rounded"
    static let serif="serif"
    static let monospaced="monospaced"
    static let defaults=[theme,system,rounded,serif,monospaced]
    static func name(_ choice:String)->String {
        switch choice {
        case theme:return "Theme default"
        case system:return "System default"
        case rounded:return "Rounded"
        case serif:return "Serif"
        case monospaced:return "Monospaced"
        default:return choice.hasPrefix("font:") ? String(choice.dropFirst(5)) : "Theme default"
        }
    }
    static func size(_ style:Font.TextStyle)->CGFloat {
        switch style {
        case .largeTitle:return 34
        case .title:return 28
        case .title2:return 22
        case .title3:return 20
        case .headline,.body:return 17
        case .callout:return 16
        case .subheadline:return 15
        case .footnote:return 13
        case .caption:return 12
        case .caption2:return 11
        @unknown default:return 17
        }
    }
    @MainActor static func font(_ choice:String,style:Font.TextStyle,weight:Font.Weight?=nil,pointSize:CGFloat?=nil)->Font? {
        switch choice {
        case theme:return nil
        case system:return Font.system(style,design:.default).weight(weight ?? (style == .headline ? .semibold : .regular))
        case rounded:return Font.system(style,design:.rounded).weight(weight ?? (style == .headline ? .semibold : .regular))
        case serif:return Font.system(style,design:.serif).weight(weight ?? (style == .headline ? .semibold : .regular))
        case monospaced:return Font.system(style,design:.monospaced).weight(weight ?? (style == .headline ? .semibold : .regular))
        default:
            guard choice.hasPrefix("font:") else{return nil}
            let face=String(choice.dropFirst(5))
            guard UIFont(name:face,size:17) != nil else{return nil}
            let font=Font.custom(face,size:pointSize ?? size(style),relativeTo:style)
            if let weight {return font.weight(weight)}
            return font
        }
    }
}
private struct GarlicFontChoiceKey:EnvironmentKey {
    static let defaultValue="theme"
}
extension EnvironmentValues {
    var garlicFontChoice:String {
        get {self[GarlicFontChoiceKey.self]}
        set {self[GarlicFontChoiceKey.self]=newValue}
    }
}
private struct GarlicFontModifier:ViewModifier {
    @Environment(\.garlicFontChoice) private var choice
    let style:Font.TextStyle
    let weight:Font.Weight?
    let fallback:Font
    var pointSize:CGFloat?=nil
    @MainActor func body(content:Content)->some View {
        content.font(AppFontChoice.font(choice,style:style,weight:weight,pointSize:pointSize) ?? fallback)
    }
}
extension View {
    func garlicFont(_ style:Font.TextStyle,weight:Font.Weight?=nil)->some View {
        let base=Font.system(style)
        let fallback=weight.map{base.weight($0)} ?? base
        return modifier(GarlicFontModifier(style:style,weight:weight,fallback:fallback))
    }
    func garlicBrandFont(_ face:String,size:CGFloat,relativeTo style:Font.TextStyle,weight:Font.Weight)->some View {
        modifier(GarlicFontModifier(style:style,weight:weight,fallback:.custom(face,size:size,relativeTo:style),pointSize:size))
    }
}
@MainActor struct AppFontSettings:View {
    @Environment(\.garlicScreenPalette) private var palette
    @AppStorage("appFontSelection") private var selection=AppFontChoice.theme
    @State private var faces:[String]=[]
    @State private var search=""
    private var visible:[String] {
        faces.filter{search.isEmpty || $0.localizedCaseInsensitiveContains(search)}
    }
    var body:some View {
        List {
            Section {
                Text("Preview: GarlicTransfer")
                    .font(AppFontChoice.font(selection,style:.title2) ?? .title2)
                Button("Reset font"){selection=AppFontChoice.theme}.disabled(selection==AppFontChoice.theme)
            }.listRowBackground(palette.card)
            Section("System fonts") {
                ForEach(AppFontChoice.defaults,id:\.self){row($0)}
            }.listRowBackground(palette.card)
            Section("Available fonts") {
                ForEach(visible,id:\.self){row("font:"+$0)}
            }.listRowBackground(palette.card)
        }.garlicListBackground(palette.background)
         .navigationTitle("Fonts")
         .searchable(text:$search,prompt:"Find a font")
         .onAppear{
             let installed=UIFont.familyNames.flatMap{UIFont.fontNames(forFamilyName:$0)}
             let bundled=["Rajdhani-Regular","Rajdhani-SemiBold","Rajdhani-Bold"].filter{UIFont(name:$0,size:17) != nil}
             faces=Set(installed+bundled).sorted{$0.localizedStandardCompare($1) == .orderedAscending}
         }
    }
    private func row(_ choice:String)->some View {
        Button {selection=choice} label:{
            HStack {
                if AppFontChoice.defaults.contains(choice) {
                    Text(LocalizedStringKey(AppFontChoice.name(choice)))
                        .font(AppFontChoice.font(choice,style:.body) ?? .body)
                } else {
                    Text(AppFontChoice.name(choice))
                        .font(AppFontChoice.font(choice,style:.body) ?? .body)
                }
                Spacer()
                if selection==choice {Image(systemName:"checkmark")}
            }.foregroundStyle(.primary)
        }.accessibilityAddTraits(selection==choice ? .isSelected : [])
    }
}
