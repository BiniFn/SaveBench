import SwiftUI
import GarlicCore

// Display-only account aliases. Never modify the real account values.
@MainActor extension Model {
    func privacyAccountName(_ account:SavedPSNAccount,enabled:Bool)->String {
        guard enabled else{return account.name}
        return localized("Account \((psnAccounts.accounts.firstIndex(where:{$0.id==account.id}) ?? 0)+1)")
    }
}

// SwiftUI secure entry prevents the original value from becoming a display label.
struct PrivacyTextField:View {
    @AppStorage("privacyMode") private var privacyMode=false
    let title:LocalizedStringKey
    @Binding var text:String
    init(_ title:LocalizedStringKey,text:Binding<String>) {
        self.title=title
        self._text=text
    }
    var body:some View {
        Group {
            if privacyMode {
                SecureField(title,text:$text).textContentType(nil)
            } else {
                TextField(title,text:$text)
            }
        }
    }
}

extension View {
    // Search queries are intentionally visible in both modes. Keep the native
    // navigation search layout instead of inserting a field into the top safe area.
    func privacySearchable(text:Binding<String>,prompt:LocalizedStringKey)->some View {
        searchable(text:text,prompt:Text(prompt))
    }
}

@MainActor extension Model {
    func privateReport(_ message:String,enabled:Bool)->String {
        var safe=PrivacyText.redactCredentials(message,known:diagnosticCredentials)
        guard enabled else{return safe}
        let names=psnAccounts.accounts.map(\.name)+located.map{$0.info.name}+downloadProfiles.map(\.name)+[selectedConsole?.info.name ?? "",garlicSavesAccount?.username ?? ""]
        var secrets=items.flatMap{[$0.account,$0.ownerID ?? ""]}
        secrets.append(contentsOf:psnAccounts.accounts.map(\.accountID))
        for secret in Set(secrets) where !secret.isEmpty {
            safe=safe.replacingOccurrences(of:secret,with:"[hidden]",options:.caseInsensitive)
        }
        return PrivacyText.redact(safe,names:names)
    }
    func displayStatus(_ message:String,privateMode:Bool)->String {
        AppLocalization.displayCopy(privateReport(AppLocalization.translatedMessage(privateReport(message,enabled:privateMode),language:uiLanguage),enabled:privateMode))
    }
}
