package com.garlictransfer.core

/**
 * How the save list is shown, as on the desktop app: saves first, one group per
 * PS5 user (in the user list order), then everything else under "Other content
 * (experimental)": applications, profiles, media and miscellaneous entries
 * (the raw "00…" folders). Only saves are picked by "Select all".
 */
data class EntryGroups(
    val saves: List<UserSaves>,
    val apps: List<SaveEntry>,
    val profiles: List<SaveEntry>,
    val media: List<SaveEntry>,
    val other: List<SaveEntry>,
) {
    data class UserSaves(val owner: String, val name: String, val entries: List<SaveEntry>)

    val experimental: List<SaveEntry> get() = apps + profiles + media + other
    val saveIds: Set<Long> get() = saves.flatMap { group -> group.entries.map { it.id } }.toSet()

    companion object {
        fun of(entries: List<SaveEntry>, users: List<ConsoleUser>): EntryGroups {
            val byTitle = compareBy<SaveEntry, String>(String.CASE_INSENSITIVE_ORDER) { it.title }.thenBy { it.id }
            val userOrder = users.mapIndexed { index, user -> user.id.lowercase() to index }.toMap()
            val saves = entries.filter { it.kind == EntryKind.SAVE }
                .groupBy { it.owner.lowercase() }
                .entries
                .sortedWith(compareBy<Map.Entry<String, List<SaveEntry>>> { userOrder[it.key] ?: Int.MAX_VALUE }.thenBy { it.key })
                .map { (owner, list) ->
                    val user = users.firstOrNull { it.id.equals(owner, ignoreCase = true) }
                    UserSaves(list.first().owner, user?.name?.takeIf { it.isNotBlank() } ?: list.first().owner, list.sortedWith(byTitle))
                }
            fun kind(kind: EntryKind) = entries.filter { it.kind == kind }.sortedWith(byTitle)
            return EntryGroups(saves, kind(EntryKind.APP), kind(EntryKind.PROFILE), kind(EntryKind.MEDIA), kind(EntryKind.OTHER))
        }
    }
}
