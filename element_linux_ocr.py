"""Local label reading for the Linux inspector. No screen data leaves the process."""
import atexit
import ctypes as C
from functools import lru_cache
from pathlib import Path
import re
from decimal import Decimal
import threading

_local = threading.local()


@atexit.register
def release_reader():
    _local.reader = None


class Reader:
    def __init__(self):
        # Only load the system library. Do not search the working directory.
        lib = next((p for p in (Path("/usr/lib64/libtesseract.so.5"), Path("/usr/lib64/libtesseract.so.4"))
                    if p.is_file()), None)
        if not lib:
            raise OSError("Install tesseract and its English language data")
        self.lib = C.CDLL(str(lib))
        if hasattr(self.lib, "omp_set_num_threads"):
            self.lib.omp_set_num_threads(1)
        ptr, i, s = C.c_void_p, C.c_int, C.c_char_p
        for name, result, *args in [
            ("BaseAPICreate", ptr), ("BaseAPIDelete", None, ptr),
            ("BaseAPIInit3", i, ptr, s, s), ("BaseAPISetPageSegMode", None, ptr, i),
            ("BaseAPISetImage", None, ptr, s, i, i, i, i),
            ("BaseAPIGetUTF8Text", ptr, ptr), ("BaseAPIMeanTextConf", i, ptr),
            ("BaseAPISetVariable", i, ptr, s, s), ("DeleteText", None, ptr),
        ]:
            f = getattr(self.lib, "Tess" + name)
            f.argtypes, f.restype = args, result
        self.api = self.lib.TessBaseAPICreate()
        if not self.api or self.lib.TessBaseAPIInit3(self.api, None, b"eng"):
            raise OSError("Tesseract needs English data")
        self.lib.TessBaseAPISetPageSegMode(self.api, 7)
        self.lib.TessBaseAPISetVariable(self.api, b"user_defined_dpi", b"300")

    def __del__(self):
        if getattr(self, "api", None):
            self.lib.TessBaseAPIDelete(self.api)

    def read(self, buf, stride, numeric):
        self.lib.TessBaseAPISetVariable(self.api, b"tessedit_char_whitelist",
                                        b"0123456789.-" if numeric else b"")
        self.lib.TessBaseAPISetImage(self.api, buf, stride, len(buf)//stride, 1, stride)
        result = self.lib.TessBaseAPIGetUTF8Text(self.api)
        if not result:
            return "", 0
        try:
            return C.string_at(result).decode("utf8").strip(), self.lib.TessBaseAPIMeanTextConf(self.api)
        finally:
            self.lib.TessDeleteText(result)


def scale(data, width, factor, level):
    # Invert dark UI text, extend the margins and enlarge each row.
    table = bytes(255 - min(255, max(0, (v-52)*255//level)) for v in range(256))
    image = data.translate(table)
    pad = b"\xff"*12
    k = factor
    stride = width*k+24
    edge = b"\xff"*(stride*10)
    output = [edge]
    for j in range(0,len(image),width):
        row = image[j:j+width]
        enlarged = bytes((l*(k-i)+r*i)//k for l,r in zip(row,row[1:]+b"\xff") for i in range(k))
        if j:
            for i in range(k):
                output.append(pad+bytes((x*(k-i)+y*i)//k for x,y in zip(prev,enlarged))+pad)
        prev = enlarged
    return b"".join(output)+edge,stride


@lru_cache(maxsize=512)
def text(data, width, numeric=False, factor=3, level=134):
    if not data or width < 1 or len(data)%width or len(data)>6000 or max(data)<125:
        return "", 0
    if not hasattr(_local, "reader"):
        try:
            _local.reader = Reader()
        except (OSError, AttributeError):
            _local.reader = None
    if _local.reader is None:
        return "", 0
    return _local.reader.read(*scale(data, width, factor, level), numeric)



def label(data, width):
    name, confidence = text(data, width)
    if confidence < 65 or not 1 <= len(name) <= 64 or not name.isprintable():
        return None
    return name if text(data, width, factor=4)[0] == name else None


def decimal(data, width):
    reading, confidence = text(data, width, True)
    if (confidence < 65 or not re.fullmatch(r"-?\d{1,6}(?:\.\d{1,6})?", reading)
            or text(data, width, True, 4)[0] != reading):
        return None
    return Decimal(reading)
