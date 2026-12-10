"""Riwayat perubahan untuk Urungkan (Ctrl+Z) dan Ulangi (Ctrl+Shift+Z).

Tanpa GUI, jadi bisa dites langsung. Yang disimpan adalah salinan utuh data proyek
(Proyek.to_dict()) setiap kali ada perubahan, bukan daftar perintah. Cara ini sederhana
dan tidak bisa "tidak sinkron": mengurungkan berarti memuat kembali keadaan sebelumnya.
"""
import copy

class Riwayat:
    def __init__(self, batas=100):
        self.batas = batas
        self._undo = []
        self._redo = []
        self._kini = None

    @property
    def kini(self):
        return self._kini

    def mulai(self, keadaan):
        """Mulai riwayat baru (saat Baru, Buka, atau memuat Contoh)."""
        self._undo.clear()
        self._redo.clear()
        self._kini = copy.deepcopy(keadaan)

    def catat(self, keadaan):
        """Catat keadaan baru. Kembali True jika berbeda dari keadaan sekarang."""
        if self._kini is not None and keadaan == self._kini:
            return False
        if self._kini is not None:
            self._undo.append(self._kini)
            if len(self._undo) > self.batas:
                del self._undo[0]
        self._kini = copy.deepcopy(keadaan)
        self._redo.clear()      # perubahan baru menghapus jalur "ulangi"
        return True

    def bisa_undo(self):
        return bool(self._undo)

    def bisa_redo(self):
        return bool(self._redo)

    def undo(self):
        """Mundur satu langkah. Kembalikan keadaan yang harus dimuat, atau None."""
        if not self._undo:
            return None
        self._redo.append(self._kini)
        self._kini = self._undo.pop()
        return copy.deepcopy(self._kini)

    def redo(self):
        """Maju satu langkah. Kembalikan keadaan yang harus dimuat, atau None."""
        if not self._redo:
            return None
        self._undo.append(self._kini)
        self._kini = self._redo.pop()
        return copy.deepcopy(self._kini)
