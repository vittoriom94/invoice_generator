import pytest
from unittest.mock import patch, MagicMock
import datetime

from plugins.reimbursement_form import run, FONTSIZE
from models.config import ReimbursementFormConfig
from models.requests import Reimbursement, InvoicePostData


@pytest.fixture
def reimbursement_form_config():
    """Fixture for reimbursement form plugin configuration"""
    return ReimbursementFormConfig(pdf_path="/path/to/form.pdf")


@pytest.fixture
def invoice_with_reimbursements():
    """Fixture for invoice data with multiple reimbursements"""
    return InvoicePostData(
        startDate=datetime.date(2024, 1, 1),
        endDate=datetime.date(2024, 1, 31),
        currentDate=datetime.date(2024, 1, 31),
        reimbursements=[
            Reimbursement(
                name="Office Supplies",
                additionalInfo="Pens",
                amount=50.00,
                currency="USD",
                date=datetime.date(2024, 1, 15),
                filename="receipt1.pdf",
            ),
            Reimbursement(
                name="Travel",
                additionalInfo="Train ticket",
                amount=100.00,
                currency="USD",
                date=datetime.date(2024, 1, 20),
                filename="receipt2.pdf",
            ),
        ],
        reimbursementsReason="Monthly business expenses",
    )


@pytest.mark.unit
class TestReimbursementFormPlugin:
    """Tests for the reimbursement form plugin"""

    @patch("plugins.reimbursement_form.get_config")
    @patch("plugins.reimbursement_form.pymupdf.open")
    async def test_run_opens_pdf_from_config_path(
        self,
        mock_pymupdf_open,
        mock_get_config,
        reimbursement_form_config,
        sample_config,
        invoice_with_reimbursements,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin opens the PDF from config path"""
        mock_get_config.return_value = sample_config

        # Mock PDF document
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf.tobytes.return_value = b"filled pdf content"
        mock_pymupdf_open.return_value = mock_pdf

        files = []

        await run(
            config=reimbursement_form_config,
            invoice=invoice_with_reimbursements,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Verify PDF was opened with correct path
        mock_pymupdf_open.assert_called_once_with("/path/to/form.pdf")

    @patch("plugins.reimbursement_form.get_config")
    @patch("plugins.reimbursement_form.pymupdf.open")
    async def test_run_inserts_employee_name(
        self,
        mock_pymupdf_open,
        mock_get_config,
        reimbursement_form_config,
        sample_config,
        invoice_with_reimbursements,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin inserts employee name into PDF"""
        mock_get_config.return_value = sample_config

        # Mock PDF document
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf.tobytes.return_value = b"filled pdf"
        mock_pymupdf_open.return_value = mock_pdf

        files = []

        await run(
            config=reimbursement_form_config,
            invoice=invoice_with_reimbursements,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Verify employee name was inserted
        insert_text_calls = mock_page.insert_text.call_args_list
        employee_name_call = insert_text_calls[0]

        assert employee_name_call[0][0] == (180, 170)
        assert "John Doe" in employee_name_call[0][1]
        assert employee_name_call[1]["fontsize"] == FONTSIZE

    @patch("plugins.reimbursement_form.get_config")
    @patch("plugins.reimbursement_form.pymupdf.open")
    @patch("plugins.reimbursement_form.datetime")
    async def test_run_inserts_current_date(
        self,
        mock_datetime,
        mock_pymupdf_open,
        mock_get_config,
        reimbursement_form_config,
        sample_config,
        invoice_with_reimbursements,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin inserts current date into PDF"""
        mock_get_config.return_value = sample_config
        mock_datetime.datetime.now.return_value = datetime.datetime(2024, 1, 31, 10, 30)

        # Mock PDF document
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf.tobytes.return_value = b"filled pdf"
        mock_pymupdf_open.return_value = mock_pdf

        files = []

        await run(
            config=reimbursement_form_config,
            invoice=invoice_with_reimbursements,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Verify date was inserted
        insert_text_calls = mock_page.insert_text.call_args_list
        date_call = insert_text_calls[1]

        assert date_call[0][0] == (480, 170)
        assert "2024-01-31" in date_call[0][1]

    @patch("plugins.reimbursement_form.get_config")
    @patch("plugins.reimbursement_form.pymupdf.open")
    async def test_run_inserts_reimbursement_reason(
        self,
        mock_pymupdf_open,
        mock_get_config,
        reimbursement_form_config,
        sample_config,
        invoice_with_reimbursements,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin inserts reimbursement reason into PDF"""
        mock_get_config.return_value = sample_config

        # Mock PDF document
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf.tobytes.return_value = b"filled pdf"
        mock_pymupdf_open.return_value = mock_pdf

        files = []

        await run(
            config=reimbursement_form_config,
            invoice=invoice_with_reimbursements,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Verify reason was inserted using insert_textbox
        mock_page.insert_textbox.assert_called_once()
        textbox_call = mock_page.insert_textbox.call_args

        assert textbox_call[0][0] == (60, 430, 550, 470)
        assert textbox_call[0][1] == "Monthly business expenses"

    @patch("plugins.reimbursement_form.get_config")
    @patch("plugins.reimbursement_form.pymupdf.open")
    async def test_run_inserts_all_reimbursements(
        self,
        mock_pymupdf_open,
        mock_get_config,
        reimbursement_form_config,
        sample_config,
        invoice_with_reimbursements,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin inserts all reimbursement items into PDF"""
        mock_get_config.return_value = sample_config

        # Mock PDF document
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf.tobytes.return_value = b"filled pdf"
        mock_pymupdf_open.return_value = mock_pdf

        files = []

        await run(
            config=reimbursement_form_config,
            invoice=invoice_with_reimbursements,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Get all insert_text calls
        insert_text_calls = mock_page.insert_text.call_args_list

        # Should have: employee name, date, 2 reimbursements x 4 fields each, total
        # = 2 + (2 * 4) + 1 = 11 calls
        assert len(insert_text_calls) >= 10

        # Find the call with the reimbursement date
        date_found = any("01-15-2024" in str(call[0][1]) for call in insert_text_calls)
        assert date_found

        # Find the call with the reimbursement name
        name_found = any(
            "Office Supplies" in str(call[0][1]) for call in insert_text_calls
        )
        assert name_found

        # Find the call with the reimbursement amount
        amount_found = any("50.00USD" in str(call[0][1]) for call in insert_text_calls)
        assert amount_found

    @patch("plugins.reimbursement_form.get_config")
    @patch("plugins.reimbursement_form.pymupdf.open")
    async def test_run_calculates_total_correctly(
        self,
        mock_pymupdf_open,
        mock_get_config,
        reimbursement_form_config,
        sample_config,
        invoice_with_reimbursements,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin calculates and inserts correct total"""
        mock_get_config.return_value = sample_config

        # Mock PDF document
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf.tobytes.return_value = b"filled pdf"
        mock_pymupdf_open.return_value = mock_pdf

        files = []

        await run(
            config=reimbursement_form_config,
            invoice=invoice_with_reimbursements,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Get all insert_text calls
        insert_text_calls = mock_page.insert_text.call_args_list

        # Find the total amount call (should be at position (330, 392))
        total_call = None
        for call in insert_text_calls:
            if call[0][0] == (330, 392):
                total_call = call
                break

        assert total_call is not None
        # Total should be 50.00 + 100.00 = 150.00
        assert "150.00" in total_call[0][1]

    @patch("plugins.reimbursement_form.get_config")
    @patch("plugins.reimbursement_form.pymupdf.open")
    async def test_run_appends_filled_pdf_to_files(
        self,
        mock_pymupdf_open,
        mock_get_config,
        reimbursement_form_config,
        sample_config,
        invoice_with_reimbursements,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin appends filled PDF to files list"""
        mock_get_config.return_value = sample_config

        # Mock PDF document
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf.tobytes.return_value = b"filled pdf content"
        mock_pymupdf_open.return_value = mock_pdf

        files = []

        await run(
            config=reimbursement_form_config,
            invoice=invoice_with_reimbursements,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Verify file was added
        assert len(files) == 1
        assert files[0].filename == "Reimbursement form.pdf"
        assert files[0].data == b"filled pdf content"

    @patch("plugins.reimbursement_form.get_config")
    @patch("plugins.reimbursement_form.pymupdf.open")
    async def test_run_formats_currency_correctly(
        self,
        mock_pymupdf_open,
        mock_get_config,
        reimbursement_form_config,
        sample_config,
        invoice_with_reimbursements,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin formats currency with 2 decimal places"""
        mock_get_config.return_value = sample_config

        # Add a reimbursement with irregular decimal places
        invoice_with_reimbursements.reimbursements[0].amount = 50.5

        # Mock PDF document
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf.tobytes.return_value = b"filled pdf"
        mock_pymupdf_open.return_value = mock_pdf

        files = []

        await run(
            config=reimbursement_form_config,
            invoice=invoice_with_reimbursements,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Get all insert_text calls
        insert_text_calls = mock_page.insert_text.call_args_list

        # Find amount with proper formatting (should be "50.50", not "50.5")
        amount_found = any("50.50" in str(call[0][1]) for call in insert_text_calls)
        assert amount_found

    @patch("plugins.reimbursement_form.get_config")
    @patch("plugins.reimbursement_form.pymupdf.open")
    async def test_run_with_no_reimbursements(
        self,
        mock_pymupdf_open,
        mock_get_config,
        reimbursement_form_config,
        sample_config,
        sample_invoice_data_no_reimbursements,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin handles invoices with no reimbursements"""
        mock_get_config.return_value = sample_config

        # Mock PDF document
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf.tobytes.return_value = b"filled pdf"
        mock_pymupdf_open.return_value = mock_pdf

        files = []

        await run(
            config=reimbursement_form_config,
            invoice=sample_invoice_data_no_reimbursements,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Should still add the filled PDF to files
        assert len(files) == 1

        # Get all insert_text calls
        insert_text_calls = mock_page.insert_text.call_args_list

        # Total should be 0.00
        total_call = None
        for call in insert_text_calls:
            if call[0][0] == (330, 392):
                total_call = call
                break

        assert total_call is not None
        assert "0.00" in total_call[0][1]
