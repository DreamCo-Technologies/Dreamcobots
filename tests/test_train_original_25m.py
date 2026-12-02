import tempfile
import unittest
from pathlib import Path

from buddy.certification.train_original_25m import train


class Original25MTrainerTests(unittest.TestCase):
    def test_trainer_requires_all_inputs_before_creating_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = root / "train.txt"
            data.write_bytes(b"local fixture data")
            output = root / "weights"
            with self.assertRaisesRegex(PermissionError, "independent holdout"):
                train(
                    str(data),
                    str(output),
                    steps=1,
                    holdout_data_path=str(root / "missing-holdout.txt"),
                    authorization_path=str(root / "missing-authorization.json"),
                    context=16,
                )
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
