import io
import tarfile
import unittest
import zipfile

from onlyhere.matching import Status, check

from .helpers import TreeTestCase
from .pictures import jpeg


def zip_bytes(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def tar_bytes(files, mode="w:gz"):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode=mode) as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class ArchiveMatchingTest(TreeTestCase):
    def only_file(self, library_files, source_data=b"precious", name="a", **options):
        source = self.tree("card", {name: source_data})
        library = self.tree("lib", library_files)
        result = check(source, [library], **options)
        return result, result.files[0], library

    def test_copy_inside_a_zip_counts(self):
        _, found, library = self.only_file({"old.zip": zip_bytes({"x/y": b"precious"})})

        self.assertEqual(found.status, Status.COPIED)
        self.assertEqual(found.where, f"{library / 'old.zip'}!x/y")

    def test_copy_inside_tar_archives_counts(self):
        for name, mode in (("a.tar", "w"), ("a.tar.gz", "w:gz"), ("a.tgz", "w:gz"),
                           ("a.tar.bz2", "w:bz2"), ("a.tar.xz", "w:xz")):
            with self.subTest(name=name):
                source = self.tree("card-" + name, {"a": b"precious"})
                library = self.tree("lib-" + name, {name: tar_bytes({"m": b"precious"}, mode)})
                self.assertEqual(check(source, [library]).files[0].status, Status.COPIED)

    def test_picture_with_different_metadata_inside_a_zip(self):
        _, found, _ = self.only_file(
            {"takeout.zip": zip_bytes({"p.jpg": jpeg()})},
            source_data=jpeg(exif=b"date"), name="a.jpg",
        )
        self.assertEqual(found.status, Status.METADATA_DIFFERS)

    def test_archives_can_be_switched_off(self):
        _, found, _ = self.only_file(
            {"old.zip": zip_bytes({"y": b"precious"})}, archives=False
        )
        self.assertEqual(found.status, Status.ONLY_HERE)

    def test_damaged_archive_is_a_warning(self):
        result, found, _ = self.only_file(
            {"bad.zip": b"PK\x03\x04 garbage", "cut.tar.gz": tar_bytes({"m": b"precious" * 99})[:30]}
        )
        self.assertEqual(found.status, Status.ONLY_HERE)
        self.assertEqual(len(result.warnings), 2)

    def test_encrypted_zip_member_is_a_warning(self):
        data = bytearray(zip_bytes({"s": b"precious"}))
        # set the "encrypted" flag in the local and central directory headers
        data[data.index(b"PK\x03\x04") + 6] |= 1
        data[data.index(b"PK\x01\x02") + 8] |= 1

        result, found, _ = self.only_file({"locked.zip": bytes(data)})

        self.assertEqual(found.status, Status.ONLY_HERE)
        self.assertEqual(len(result.warnings), 1)


if __name__ == "__main__":
    unittest.main()
