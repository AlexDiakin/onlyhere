import io
import unittest

from onlyhere.matching import Status, check
from onlyhere.media import fingerprint, jpeg_data_size

from .helpers import TreeTestCase
from .pictures import jpeg, png


def of(data, name):
    return fingerprint(io.BytesIO(data), name)


class JpegFingerprintTest(unittest.TestCase):
    def test_exif_comment_and_profile_do_not_change_it(self):
        plain = of(jpeg(), "a.jpg")
        tagged = of(jpeg(exif=b"GPS", comment=b"hi", icc=b"profile"), "a.JPEG")

        self.assertIsNotNone(plain)
        self.assertEqual(plain, tagged)

    def test_image_data_changes_it(self):
        self.assertNotEqual(of(jpeg(scan=b"\x01"), "a.jpg"), of(jpeg(scan=b"\x02"), "a.jpg"))

    def test_data_after_the_image_changes_it(self):
        # phone "motion photos" keep a video behind the picture
        self.assertNotEqual(of(jpeg(), "a.jpg"), of(jpeg(trailer=b"video"), "a.jpg"))

    def test_broken_files_have_no_fingerprint(self):
        for data in (b"", b"\xff\xd8", b"\xff\xd8\xff\xe1\x00", jpeg()[:20], b"not a jpeg"):
            with self.subTest(data=data):
                self.assertIsNone(of(data, "a.jpg"))


class JpegDataSizeTest(unittest.TestCase):
    """A cheap check that rules out candidates without reading the whole file."""

    def of(self, data):
        return jpeg_data_size(io.BytesIO(data), len(data))

    def test_ignores_metadata_but_not_image_length(self):
        self.assertEqual(self.of(jpeg()), self.of(jpeg(exif=b"GPS" * 100, comment=b"c")))
        self.assertNotEqual(self.of(jpeg(scan=b"\x01")), self.of(jpeg(scan=b"\x01\x02")))

    def test_reads_only_the_header(self):
        data = jpeg(scan=b"\x01" * 100_000)
        stream = io.BytesIO(data)
        jpeg_data_size(stream, len(data))
        self.assertLess(stream.tell(), 1000)

    def test_broken_files_have_none(self):
        self.assertIsNone(self.of(b"not a jpeg"))
        self.assertIsNone(self.of(jpeg()[:10]))


class PngFingerprintTest(unittest.TestCase):
    def test_text_chunks_do_not_change_it(self):
        self.assertIsNotNone(of(png(), "a.png"))
        self.assertEqual(of(png(), "a.png"), of(png(text=b"edited"), "a.png"))

    def test_pixels_and_trailing_data_change_it(self):
        self.assertNotEqual(of(png(), "a.png"), of(png(pixels=b"\x00\x00"), "a.png"))
        self.assertNotEqual(of(png(), "a.png"), of(png(trailer=b"x"), "a.png"))

    def test_broken_files_have_no_fingerprint(self):
        for data in (b"", png()[:20], png()[:-12], b"not a png"):
            with self.subTest(data=data):
                self.assertIsNone(of(data, "a.png"))


class OtherTypesTest(unittest.TestCase):
    def test_other_file_types_have_no_fingerprint(self):
        self.assertIsNone(of(jpeg(), "a.txt"))


class MetadataMatchingTest(TreeTestCase):
    def test_picture_with_different_metadata_is_its_own_category(self):
        source = self.tree("card", {"a.jpg": jpeg(exif=b"with GPS position")})
        library = self.tree("lib", {"stripped.jpg": jpeg()})

        found = check(source, [library]).files[0]

        self.assertEqual(found.status, Status.METADATA_DIFFERS)
        self.assertEqual(found.where, str(library / "stripped.jpg"))

    def test_identical_copy_wins_over_metadata_match(self):
        source = self.tree("card", {"a.png": png(text=b"mine")})
        library = self.tree("lib", {"1.png": png(), "2.png": png(text=b"mine")})

        self.assertEqual(check(source, [library]).files[0].status, Status.COPIED)

    def test_source_picture_is_not_matched_by_its_hard_link(self):
        source = self.tree("card", {"a.jpg": jpeg()})
        library = self.tree("lib", {})
        (library / "a.jpg").hardlink_to(source / "a.jpg")

        self.assertEqual(check(source, [library]).files[0].status, Status.ONLY_HERE)


if __name__ == "__main__":
    unittest.main()
