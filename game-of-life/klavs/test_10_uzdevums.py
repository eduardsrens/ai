import importlib.util
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).with_name("10.uzdevums.py")
SPEC = importlib.util.spec_from_file_location("klavs_game_of_life", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class NextGenerationTests(unittest.TestCase):
    def test_blinker_oscillates(self):
        blinker = {(1, 0), (1, 1), (1, 2)}
        self.assertEqual(
            MODULE.next_generation(blinker, rows=5, columns=5),
            {(0, 1), (1, 1), (2, 1)},
        )

    def test_block_is_still(self):
        block = {(0, 0), (0, 1), (1, 0), (1, 1)}
        self.assertEqual(MODULE.next_generation(block, rows=5, columns=5), block)

    def test_isolated_cell_dies(self):
        self.assertEqual(MODULE.next_generation({(2, 2)}, rows=5, columns=5), set())

    def test_cells_do_not_escape_at_grid_edges(self):
        rows = columns = 3
        edge_patterns = (
            ({(0, 0), (0, 1), (0, 2)}, {(0, 1), (1, 1)}),
            ({(2, 0), (2, 1), (2, 2)}, {(1, 1), (2, 1)}),
            ({(0, 0), (1, 0), (2, 0)}, {(1, 0), (1, 1)}),
            ({(0, 2), (1, 2), (2, 2)}, {(1, 1), (1, 2)}),
        )

        for pattern, expected in edge_patterns:
            with self.subTest(pattern=pattern):
                self.assertEqual(
                    MODULE.next_generation(pattern, rows=rows, columns=columns),
                    expected,
                )


if __name__ == "__main__":
    unittest.main()
