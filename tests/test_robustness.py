"""Damaged and hostile files must never crash the check or change its verdict."""

import io
import random
import unittest

from onlyhere.matching import Status, check
from onlyhere.media import fingerprint, jpeg_data_size

from .helpers import TreeTestCase
from .pictures import jpeg, png
from .test_archives import tar_bytes, zip_bytes

ROUNDS = 400


def damage(data, rng):
    data = bytearray(data)
    for _ in range(rng.randint(1, 6)):
        kind = rng.choice(("flip", "cut", "insert", "huge-length"))
        if kind == "flip" and data:
            data[rng.randrange(len(data))] = rng.randrange(256)
        elif kind == "cut" and data:
            del data[rng.randrange(len(data)):]
        elif kind == "insert":
            data[rng.randrange(len(data) + 1):0] = bytes(rng.randrange(256) for _ in range(rng.randint(1, 8)))
        elif data:
            at = rng.randrange(len(data))
            data[at:at + 4] = b"\xff\xff\xff\xff"
    return bytes(data)


class PictureParsersTest(unittest.TestCase):
    def test_damaged_pictures_give_a_fingerprint_or_none_but_never_raise(self):
        rng = random.Random(20261202)
        for original, name in ((jpeg(exif=b"x", comment=b"y"), "a.jpg"), (png(text=b"t"), "a.png")):
            for _ in range(ROUNDS):
                data = damage(original, rng)
                result = fingerprint(io.BytesIO(data), name)
                self.assertTrue(result is None or isinstance(result, str))
                size = jpeg_data_size(io.BytesIO(data), len(data))
                self.assertTrue(size is None or isinstance(size, int))

    def test_a_png_claiming_a_four_gigabyte_chunk_is_rejected_without_reading_that_much(self):
        data = b"\x89PNG\r\n\x1a\n" + b"\xff\xff\xff\xff" + b"IDAT" + b"x" * 100

        self.assertIsNone(fingerprint(io.BytesIO(data), "a.png"))


class CheckSurvivesBrokenLibrariesTest(TreeTestCase):
    def test_damaged_archives_and_pictures_never_make_a_missing_file_look_copied(self):
        rng = random.Random(7)
        files = {"precious.jpg": jpeg(scan=b"unique image data")}
        library_files = {}
        for number in range(40):
            library_files[f"z{number}.zip"] = damage(zip_bytes({"p.jpg": files["precious.jpg"][::-1], "q": b"x" * 50}), rng)
            library_files[f"t{number}.tar.gz"] = damage(tar_bytes({"m": b"other" * 20}), rng)
            library_files[f"j{number}.jpg"] = damage(jpeg(scan=b"different"), rng)
            library_files[f"p{number}.png"] = damage(png(), rng)
        source = self.tree("card", files)
        library = self.tree("lib", library_files)

        result = check(source, [library])

        self.assertEqual(result.files[0].status, Status.ONLY_HERE)


if __name__ == "__main__":
    unittest.main()
