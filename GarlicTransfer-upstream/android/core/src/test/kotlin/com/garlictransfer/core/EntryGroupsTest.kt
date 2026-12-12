package com.garlictransfer.core

import org.junit.jupiter.api.Test
import org.junit.jupiter.api.Assertions.assertEquals

class EntryGroupsTest {
    private fun entry(id: Long, title: String, kind: EntryKind, owner: String = "console") =
        SaveEntry(id, title, kind, owner, 1024, false)

    @Test
    fun savesComeFirstByUserThenTheExperimentalKinds() {
        val users = listOf(ConsoleUser("1d79dda7", "klq1c"), ConsoleUser("1d79dda6", "Sam"))
        val groups = EntryGroups.of(
            listOf(
                entry(1, "PPSA04264", EntryKind.SAVE, "1d79dda6"),
                entry(2, "00000001", EntryKind.OTHER),
                entry(3, "PPSA01325", EntryKind.SAVE, "1D79DDA7"),
                entry(4, "CUSA00900", EntryKind.APP),
                entry(5, "ppsa00001", EntryKind.SAVE, "1d79dda7"),
                entry(6, "profile", EntryKind.PROFILE),
                entry(7, "video", EntryKind.MEDIA),
                entry(8, "PPSA09999", EntryKind.SAVE, "deadbeef"),
            ),
            users,
        )
        assertEquals(listOf("klq1c", "Sam", "deadbeef"), groups.saves.map { it.name })
        assertEquals(listOf(5L, 3L), groups.saves.first().entries.map { it.id })
        assertEquals(listOf(4L, 6L, 7L, 2L), groups.experimental.map { it.id })
        assertEquals(setOf(1L, 3L, 5L, 8L), groups.saveIds)
    }
}
