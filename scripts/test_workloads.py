"""Fast checks of fixture semantics, independent of the full-size pilot."""
from pathlib import Path
import tempfile
import unittest

from workloads import BASE, PLAN, generate


class Workloads(unittest.TestCase):
    def test_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'fixture.bin'
            for name, changes in PLAN.items():
                with self.subTest(case=name):
                    self.assertLessEqual(len(changes), 1)
                    spec = BASE | changes
                    spec['payload'] = 2 * spec['chunk']
                    row = generate(path, spec)
                    self.assertEqual(row, generate(path, spec))
                    data = path.read_bytes()
                    pattern = row['pattern'].encode()
                    self.assertEqual(row['bytes'], len(data))
                    self.assertEqual(row['first'], data.find(pattern))
                    if name == 'split':
                        self.assertLess(row['first'], spec['chunk'])
                        self.assertGreater(row['first'] + len(pattern), spec['chunk'])
                    if name == 'partial':
                        self.assertTrue(data.startswith((pattern[:-1] + b'!') * 2))
                    if name == 'absent':
                        self.assertEqual(row['first'], -1)
                    if name == 'baseline':
                        self.assertEqual(data[row['payload']:], b'--boundary--\n0000000000\n')


if __name__ == '__main__':
    unittest.main()
