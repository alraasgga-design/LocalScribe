import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from results import clean, save_copy, load_rows

class Results(unittest.TestCase):
    def test_copy_and_unicode(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / 'sample.srt'
            source.write_text('original')
            rows = [['00:00:00,000', '00:00:02,010', '화자 A', '안녕하세요. Hello!']]
            txt, srt = save_copy(source, rows)
            self.assertEqual(load_rows(srt), rows)
            self.assertIn('화자 A  안녕하세요.', txt.read_text(encoding='utf-8-sig'))
            self.assertNotEqual(srt, save_copy(source, rows)[1])
            self.assertEqual(source.read_text(), 'original')

    def test_tags(self):
        self.assertEqual(clean(' A  B '), 'A B')
        for tag in ['x' * 61, 'A --> B']:
            with self.assertRaises(ValueError):
                clean(tag)
