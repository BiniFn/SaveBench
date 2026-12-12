import unittest

from poc.dt_ppr_client import read_oracle_keys


class Closing:
    """A key oracle that sends some bytes, then closes the connection."""

    def __init__(self, data):
        self.data = data

    def recv(self, size):
        chunk, self.data = self.data[:size], self.data[size:]
        return chunk


class OracleKeysTest(unittest.TestCase):
    def test_full_answer_is_returned(self):
        self.assertEqual(read_oracle_keys(Closing(bytes(range(40)))), bytes(range(40)))

    def test_a_closed_oracle_is_named_as_the_oracle_not_the_ps5(self):
        for sent, shown in ((b"", "0/40"), (b"x" * 12, "12/40")):
            with self.assertRaisesRegex(EOFError, f"key oracle closed the connection without keys \\({shown} bytes\\)"):
                read_oracle_keys(Closing(sent))


if __name__ == "__main__":
    unittest.main()
