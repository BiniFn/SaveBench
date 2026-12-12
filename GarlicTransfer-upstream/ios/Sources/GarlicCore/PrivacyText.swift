import Foundation

public enum PrivacyText {
    public static func redactCredentials(_ input:String,known:[String]=[])->String {
        let patterns=[
            #"(?i)\b(?:authorization|proxy-authorization)["']?\s*[:=]\s*(?:"[^"\r\n]*"|'[^'\r\n]*'|(?:(?:bearer|basic|token)\s+)?[^\s,;}"']+)"#,
            #"(?i)\b(?:bearer|basic)\s+[A-Za-z0-9._~+/=-]+"#,
            #"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"#,
            #"(?i)\b(?:x[-_])?(?:worker[_ -]?key|job[_ -]?token|installation[_ -]?id|device[_ -]?code|user[_ -]?code)["']?\s*[:=]\s*(?:"[^"\r\n]*"|'[^'\r\n]*'|[^\s,;&}"']+)"#
        ]
        var value=input
        for pattern in patterns {
            value=value.replacingOccurrences(of:pattern,with:"[hidden]",options:.regularExpression)
        }
        for secret in known.sorted(by:{$0.count>$1.count}) where !secret.isEmpty {
            value=value.replacingOccurrences(of:secret,with:"[hidden]",options:.caseInsensitive)
        }
        return value
    }

    public static func redact(_ input:String,names:[String]=[])->String {
        var value=redactCredentials(input)
        let patterns=[
            #"(?i)\b(?:[a-f0-9]{12}|[a-f0-9]{16,}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})\b"#,
            #"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?::[0-9]{1,5})?\b"#,
            #"(?i)(?<![\w:])(?:(?:[0-9a-f]{1,4}:){7}[0-9a-f]{1,4}|(?:[0-9a-f]{1,4}:)*[0-9a-f]{0,4}::[0-9a-f:]*)(?:%[\w]+)?(?![\w:])"#,
            #"(?i)[\w.+-]+@[\w-]+(?:\.[\w-]+)+"#,
            #"(?i)(?:[a-z]:[\\/]|\\\\|(?<![\w:/])(?:~?/|file:///))[^\r\n,;<>]+"#,
        ]
        for pattern in patterns {
            value=value.replacingOccurrences(of:pattern,with:"[hidden]",options:.regularExpression)
        }
        let common:Set<String>=["ps5","ps4","console","user","garlictransfer","playstation"]
        for name in Set(names.map{$0.trimmingCharacters(in:.whitespacesAndNewlines)}).sorted(by:{$0.count>$1.count}) where name.count>=3 && !common.contains(name.lowercased()) {
            let pattern="(?<![\\p{L}\\p{N}_])"+NSRegularExpression.escapedPattern(for:name)+"(?![\\p{L}\\p{N}_])"
            value=value.replacingOccurrences(of:pattern,with:"[hidden]",options:[.regularExpression,.caseInsensitive])
        }
        return value
    }
}
