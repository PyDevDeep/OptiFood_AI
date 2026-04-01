from unittest.mock import MagicMock, patch

import pytest

from app.core.skills.barcode import detect_barcode


class TestDetectBarcode:
    @patch("app.core.skills.barcode.zxingcpp")
    @patch("app.core.skills.barcode.Image")
    def test_returns_barcode_text(self, mock_image_cls, mock_zxingcpp):
        mock_result = MagicMock()
        mock_result.text = "4820024791008"
        mock_zxingcpp.read_barcodes.return_value = [mock_result]

        mock_img = MagicMock()
        mock_image_cls.open.return_value.__enter__.return_value = mock_img

        result = detect_barcode(b"fake_image_bytes")
        assert result == "4820024791008"

    @patch("app.core.skills.barcode.zxingcpp")
    @patch("app.core.skills.barcode.Image")
    def test_returns_none_when_no_barcode(self, mock_image_cls, mock_zxingcpp):
        mock_zxingcpp.read_barcodes.return_value = []
        mock_img = MagicMock()
        mock_image_cls.open.return_value.__enter__.return_value = mock_img

        result = detect_barcode(b"no_barcode_image")
        assert result is None

    @patch("app.core.skills.barcode.Image")
    def test_returns_none_on_exception(self, mock_image_cls):
        mock_image_cls.open.side_effect = Exception("PIL error")
        result = detect_barcode(b"corrupt_bytes")
        assert result is None
