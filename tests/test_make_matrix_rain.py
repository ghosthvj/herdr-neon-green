import argparse
import importlib.util
import json
import sys
import unittest
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # Pillow lives in the uv env: uv run --with pillow python -m unittest
    Image = None

ROOT = Path(__file__).resolve().parents[1]
THEME_BACKGROUND = (4, 8, 10)  # verde-neon-cyber's background: what the terminal paints over the rain


def load_generator():
    spec = importlib.util.spec_from_file_location('matrix_rain', ROOT / 'tools' / 'make-matrix-rain.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def options(**overrides):
    values = dict(
        width=320,
        height=180,
        cell_width=8,
        cell_height=10,
        seed=7,
        density=1.0,
        min_length=3,
        max_length=8,
        min_drops=3,
        max_drops=5,
        intensity=0.95,
        glow=0.5,
        glyphs='latin',
        font=None,
    )
    values.update(overrides)
    return argparse.Namespace(**values)


def linear(channel):
    c = channel / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def theme_luma():
    r, g, b = THEME_BACKGROUND
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_behind_terminal(brightest_luma, terminal_opacity):
    """White terminal text over the wallpaper seen through `terminal_opacity`."""
    composed = brightest_luma * (1 - terminal_opacity) + theme_luma() * terminal_opacity
    return 1.05 / (linear(composed) + 0.05)


def shared_layout():
    return json.loads((ROOT / 'layouts' / 'my-green.json').read_text())


class LayoutWiring(unittest.TestCase):
    def test_root_paints_the_shipped_wallpaper(self):
        layout = shared_layout()
        background = layout['background']
        self.assertEqual(background['image'], 'backgrounds/matrix-rain.png')
        self.assertEqual(background['fit'], 'cover')
        self.assertTrue((ROOT / background['image']).is_file(), 'the layout points at an image the repo must ship')

    def test_terminal_opacity_lets_the_wallpaper_through(self):
        opacity = shared_layout()['terminal_opacity']
        self.assertGreater(opacity, 0.4, 'below this the terminal stops being readable')
        self.assertLess(opacity, 0.9, 'above this the wallpaper is invisible: the whole point of painting it')


@unittest.skipUnless(Image is not None, 'needs Pillow: uv run --with pillow python -m unittest')
class MatrixRain(unittest.TestCase):
    def setUp(self):
        self.rain = load_generator()
        self.addCleanup(lambda: sys.modules.pop('matrix_rain', None))

    def png(self, **overrides):
        import io

        buffer = io.BytesIO()
        self.rain.render(options(**overrides)).save(buffer, format='PNG', optimize=True)
        return buffer.getvalue()

    def test_same_seed_renders_the_same_wallpaper(self):
        self.assertEqual(self.png(), self.png(), 'the wallpaper must be reproducible from its seed')

    def test_a_different_seed_renders_a_different_wallpaper(self):
        self.assertNotEqual(self.png(), self.png(seed=8))

    def test_honours_the_requested_size_and_mode(self):
        image = self.rain.render(options())
        self.assertEqual(image.size, (320, 180))
        self.assertEqual(image.mode, 'RGB')

    def test_shipped_wallpaper_is_visible_but_not_crowded(self):
        # Two user verdicts bound this: "casi no se ve" (0.5% coverage) and "muy poblado" (3.2%).
        image = Image.open(ROOT / 'backgrounds' / 'matrix-rain.png').convert('L')
        histogram = image.histogram()  # exact counts at full resolution: no resampling smear
        total = sum(histogram)
        share = sum(histogram[21:]) / total
        heads = sum(histogram[121:]) / total
        self.assertGreaterEqual(share, 0.018, f'only {share:.1%} of the wallpaper shows a glyph: it reads as black')
        self.assertLessEqual(share, 0.030, f'{share:.1%} of the wallpaper shows a glyph: it reads as crowded')
        self.assertGreaterEqual(heads, 0.003, f'only {heads:.1%} bright trail heads: the rain loses its punch')

    def test_shipped_wallpaper_keeps_white_text_readable(self):
        layout = shared_layout()
        image = Image.open(ROOT / layout['background']['image']).convert('L')
        contrast = contrast_behind_terminal(image.getextrema()[1], layout['terminal_opacity'])
        self.assertGreaterEqual(contrast, 4.5, f'white text lands at {contrast:.1f}:1 over the brightest glyph')

    def test_a_dense_render_keeps_white_text_readable(self):
        image = self.rain.render(options(intensity=0.95)).convert('L')
        contrast = contrast_behind_terminal(image.getextrema()[1], shared_layout()['terminal_opacity'])
        self.assertGreaterEqual(contrast, 4.5)


if __name__ == '__main__':
    unittest.main()
