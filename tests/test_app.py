import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import app


class OutputTests(unittest.TestCase):
    def test_utf8_and_srt_timestamps(self):
        segments = [
            SimpleNamespace(start=-0.01, end=1.123, text='   Günaydın,\n Türkiye!  '),
            SimpleNamespace(start=3661.456, end=3661.456, text='Öğle vakti.'),
            SimpleNamespace(start=5, end=6, text=' \n '),
            SimpleNamespace(start=float('nan'), end=7, text='Geçersiz'),
        ]
        with tempfile.TemporaryDirectory() as folder:
            txt, srt = app.save_outputs(list(app.cues_from_segments(segments)), Path(folder), 'Kayıt')
            self.assertEqual(txt.name, 'Kayıt.txt')
            self.assertEqual(txt.read_bytes().decode('utf-8'), 'Günaydın, Türkiye!\nÖğle vakti.\n')
            self.assertEqual(srt.read_bytes().decode('utf-8'),
                             '1\n00:00:00,000 --> 00:00:01,123\nGünaydın, Türkiye!\n\n'
                             '2\n01:01:01,456 --> 01:01:01,457\nÖğle vakti.\n\n')

    def test_no_overwrite_with_collision_on_either_extension(self):
        with tempfile.TemporaryDirectory() as folder:
            parent = Path(folder)
            (parent / 'ses.srt').write_bytes(b'existing srt')
            (parent / 'ses (2).txt').write_bytes(b'existing txt')
            txt, srt = app.save_outputs([app.Cue(0, 1000, 'Merhaba')], parent, 'ses')
            self.assertEqual(txt.name, 'ses (3).txt')
            self.assertEqual(srt.name, 'ses (3).srt')
            self.assertFalse((parent / 'ses.txt').exists())
            self.assertFalse((parent / 'ses (2).srt').exists())
            self.assertEqual((parent / 'ses.srt').read_bytes(), b'existing srt')
            self.assertEqual((parent / 'ses (2).txt').read_bytes(), b'existing txt')

    def test_silence_does_not_make_empty_files(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, 'konuşma bulunamadı'):
                app.save_outputs([], Path(folder), 'sessiz')
            self.assertEqual(list(Path(folder).iterdir()), [])


class EntryTests(unittest.TestCase):
    def test_cli_uses_turkish_and_output_dir(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'Türkçe ses.wav'
            source.touch()
            dest = Path(folder) / 'Çıktılar'
            dest.mkdir()
            model = Mock()
            model.transcribe.return_value = (
                iter([SimpleNamespace(start=0, end=2, text='Türkçe konuşma')]), None
            )
            with patch('app._model', return_value=model) as load, \
                    contextlib.redirect_stdout(io.StringIO()) as stdout, \
                    contextlib.redirect_stderr(io.StringIO()):
                code = app.main([str(source), '--output-dir', str(dest), '--model', 'base', '--offline'])
            self.assertEqual(code, 0)
            load.assert_called_once()
            self.assertEqual(load.call_args.args[:2], ('base', True))
            model.transcribe.assert_called_once_with(str(source), language='tr', task='transcribe',
                                                     beam_size=5, vad_filter=True)
            self.assertIn('Türkçe ses.srt', stdout.getvalue())
            self.assertEqual((dest / 'Türkçe ses.txt').read_text(encoding='utf-8'), 'Türkçe konuşma\n')

    def test_missing_input_fails_before_importing_model(self):
        with tempfile.TemporaryDirectory() as folder:
            app_file = Path(app.__file__).resolve()
            result = subprocess.run([sys.executable, '-X', 'utf8', str(app_file),
                                     str(Path(folder) / 'missing.mp4')],
                                    capture_output=True, encoding='utf-8')
            self.assertEqual(result.returncode, 1)
            self.assertIn('bulunamadı', result.stderr)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_no_flags_uses_gui(self):
        with patch('app.gui', return_value=0) as open_gui:
            self.assertEqual(app.main([]), 0)
            open_gui.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
