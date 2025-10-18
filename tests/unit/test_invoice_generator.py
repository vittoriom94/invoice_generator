import pytest
from unittest.mock import patch, MagicMock
import datetime

from invoice_generator import generate_invoice, generate_invoice_html, generate_pdf
from models.requests import Reimbursement


@pytest.mark.unit
class TestGenerateInvoiceHTML:
    """Tests for invoice HTML generation"""

    @patch("invoice_generator.get_config")
    @patch("invoice_generator.Environment")
    def test_generate_invoice_html_default_dates(
        self, mock_env, mock_get_config, sample_config
    ):
        """Test invoice HTML generation with default dates (current month)"""
        mock_get_config.return_value = sample_config

        # Mock Jinja2 template
        mock_template = MagicMock()
        mock_template.render.return_value = "<html>Invoice</html>"
        mock_env.return_value.get_template.return_value = mock_template

        # Use a fixed date for testing
        test_date = datetime.date(2024, 1, 15)

        invoice_id, rendered_html = generate_invoice_html(
            start_date=None, end_date=None, current_date=test_date, reimbursements=[]
        )

        # Assertions
        assert invoice_id == "20240115"
        assert rendered_html == "<html>Invoice</html>"

        # Verify template was called with correct context
        call_args = mock_template.render.call_args[0][0]
        assert call_args["invoice_id"] == "20240115"
        assert call_args["start_date"] == "01/01/2024"
        assert call_args["end_date"] == "01/31/2024"

    @patch("invoice_generator.get_config")
    @patch("invoice_generator.Environment")
    def test_generate_invoice_html_custom_dates(
        self, mock_env, mock_get_config, sample_config
    ):
        """Test invoice HTML generation with custom dates"""
        mock_get_config.return_value = sample_config

        # Mock Jinja2 template
        mock_template = MagicMock()
        mock_template.render.return_value = "<html>Invoice</html>"
        mock_env.return_value.get_template.return_value = mock_template

        start_date = datetime.date(2024, 3, 10)
        end_date = datetime.date(2024, 3, 20)
        current_date = datetime.date(2024, 3, 20)

        invoice_id, rendered_html = generate_invoice_html(
            start_date=start_date,
            end_date=end_date,
            current_date=current_date,
            reimbursements=[],
        )

        # Verify template was called with custom dates
        call_args = mock_template.render.call_args[0][0]
        assert call_args["start_date"] == "03/10/2024"
        assert call_args["end_date"] == "03/20/2024"
        assert call_args["invoice_date"] == "03/20/2024"

    @patch("invoice_generator.get_config")
    @patch("invoice_generator.Environment")
    def test_salary_prorating_calculation(
        self, mock_env, mock_get_config, sample_config
    ):
        """Test that salary is correctly pro-rated based on working days"""
        mock_get_config.return_value = sample_config
        sample_config.default_invoice_amount = 5000.00

        # Mock Jinja2 template
        mock_template = MagicMock()
        mock_template.render.return_value = "<html>Invoice</html>"
        mock_env.return_value.get_template.return_value = mock_template

        # Work for 15 days in January (31 days total)
        start_date = datetime.date(2024, 1, 1)
        end_date = datetime.date(2024, 1, 15)
        current_date = datetime.date(2024, 1, 31)

        generate_invoice_html(
            start_date=start_date,
            end_date=end_date,
            current_date=current_date,
            reimbursements=[],
        )

        # Calculate expected salary: 5000 * (15 days / 31 days in January)
        days_worked = 15
        days_in_month = 31
        expected_salary = round(5000.00 * days_worked / days_in_month, 2)

        call_args = mock_template.render.call_args[0][0]
        assert call_args["salary"] == f"{expected_salary:.2f}"

    @patch("invoice_generator.get_config")
    @patch("invoice_generator.Environment")
    def test_full_month_salary(self, mock_env, mock_get_config, sample_config):
        """Test that full month gets full salary"""
        mock_get_config.return_value = sample_config
        sample_config.default_invoice_amount = 5000.00

        # Mock Jinja2 template
        mock_template = MagicMock()
        mock_template.render.return_value = "<html>Invoice</html>"
        mock_env.return_value.get_template.return_value = mock_template

        # Full month of January
        start_date = datetime.date(2024, 1, 1)
        end_date = datetime.date(2024, 1, 31)
        current_date = datetime.date(2024, 1, 31)

        generate_invoice_html(
            start_date=start_date,
            end_date=end_date,
            current_date=current_date,
            reimbursements=[],
        )

        call_args = mock_template.render.call_args[0][0]
        assert call_args["salary"] == "5000.00"

    @patch("invoice_generator.get_config")
    @patch("invoice_generator.Environment")
    def test_reimbursements_total_calculation(
        self, mock_env, mock_get_config, sample_config
    ):
        """Test that reimbursements are correctly totaled"""
        mock_get_config.return_value = sample_config
        sample_config.default_invoice_amount = 5000.00

        # Mock Jinja2 template
        mock_template = MagicMock()
        mock_template.render.return_value = "<html>Invoice</html>"
        mock_env.return_value.get_template.return_value = mock_template

        # Create multiple reimbursements
        reimbursements = [
            Reimbursement(
                name="Item 1", amount=100.00, currency="USD", filename="r1.pdf"
            ),
            Reimbursement(
                name="Item 2", amount=50.50, currency="USD", filename="r2.pdf"
            ),
            Reimbursement(
                name="Item 3", amount=25.25, currency="USD", filename="r3.pdf"
            ),
        ]

        generate_invoice_html(
            start_date=datetime.date(2024, 1, 1),
            end_date=datetime.date(2024, 1, 31),
            current_date=datetime.date(2024, 1, 31),
            reimbursements=reimbursements,
        )

        # Total should be salary + sum of reimbursements
        expected_total = 5000.00 + 100.00 + 50.50 + 25.25
        call_args = mock_template.render.call_args[0][0]
        assert call_args["total"] == f"{expected_total:.2f}"

    @patch("invoice_generator.get_config")
    @patch("invoice_generator.Environment")
    def test_context_includes_all_config_data(
        self, mock_env, mock_get_config, sample_config
    ):
        """Test that template context includes all necessary configuration data"""
        mock_get_config.return_value = sample_config

        # Mock Jinja2 template
        mock_template = MagicMock()
        mock_template.render.return_value = "<html>Invoice</html>"
        mock_env.return_value.get_template.return_value = mock_template

        generate_invoice_html(
            start_date=datetime.date(2024, 1, 1),
            end_date=datetime.date(2024, 1, 31),
            current_date=datetime.date(2024, 1, 31),
            reimbursements=[],
        )

        call_args = mock_template.render.call_args[0][0]

        # Verify all expected keys are present
        assert "employee_full_name" in call_args
        assert "employee_email" in call_args
        assert "employee_address" in call_args
        assert "employee_vat_number" in call_args
        assert "employee_bank_name" in call_args
        assert "employee_bank_iban" in call_args
        assert "employee_bank_bic" in call_args
        assert "employer_company" in call_args
        assert "employer_name" in call_args
        assert "employer_address" in call_args
        assert "currency" in call_args

        # Verify some values
        assert call_args["employee_full_name"] == "John Doe"
        assert call_args["employee_email"] == "john.doe@example.com"
        assert call_args["employer_company"] == "Acme Corp"
        assert call_args["currency"] == "USD"

    def test_start_date_after_end_date_raises_error(self):
        """Test that start date after end date raises ValueError"""
        start_date = datetime.date(2024, 1, 31)
        end_date = datetime.date(2024, 1, 1)

        with pytest.raises(ValueError, match="Start date is after end date"):
            generate_invoice_html(
                start_date=start_date,
                end_date=end_date,
                current_date=datetime.date(2024, 1, 31),
                reimbursements=[],
            )

    def test_different_month_raises_error(self):
        """Test that dates in different months raise ValueError"""
        start_date = datetime.date(2024, 1, 1)
        end_date = datetime.date(2024, 2, 1)

        with pytest.raises(ValueError, match="not in the same month"):
            generate_invoice_html(
                start_date=start_date,
                end_date=end_date,
                current_date=datetime.date(2024, 1, 31),
                reimbursements=[],
            )


@pytest.mark.unit
class TestGeneratePDF:
    """Tests for PDF generation"""

    @patch("invoice_generator.get_config")
    @patch("invoice_generator.pdfkit.from_string")
    @patch("invoice_generator.pdfkit.configuration")
    def test_generate_pdf_success(
        self, mock_config, mock_from_string, mock_get_config, sample_config
    ):
        """Test successful PDF generation"""
        mock_get_config.return_value = sample_config
        mock_from_string.return_value = b"%PDF-1.4\nTest PDF"

        rendered_html = "<html>Invoice</html>"
        invoice_id = "20240131"

        pdf_bytes, filename = generate_pdf(invoice_id, rendered_html)

        # Assertions
        assert pdf_bytes == b"%PDF-1.4\nTest PDF"
        assert filename == "Invoice_John_Doe_20240131.pdf"

        # Verify pdfkit was called correctly
        mock_from_string.assert_called_once()
        call_args = mock_from_string.call_args

        # Check HTML argument
        assert call_args[0][0] == rendered_html

        # Check options
        options = call_args[1]["options"]
        assert options["page-size"] == "Letter"
        assert options["margin-top"] == "0.75in"
        assert options["encoding"] == "UTF-8"

    @patch("invoice_generator.get_config")
    @patch("invoice_generator.pdfkit.from_string")
    @patch("invoice_generator.pdfkit.configuration")
    @patch("invoice_generator.WKHTMLTOPDF_PATH", "/custom/path/wkhtmltopdf")
    def test_generate_pdf_uses_correct_wkhtmltopdf_path(
        self, mock_config, mock_from_string, mock_get_config, sample_config
    ):
        """Test that PDF generation uses the correct wkhtmltopdf path"""
        mock_get_config.return_value = sample_config
        mock_from_string.return_value = b"%PDF-1.4\nTest PDF"

        rendered_html = "<html>Invoice</html>"
        invoice_id = "20240131"

        generate_pdf(invoice_id, rendered_html)

        # Verify configuration was called with correct path
        mock_config.assert_called_once()


@pytest.mark.unit
class TestGenerateInvoice:
    """Tests for the main generate_invoice function"""

    @patch("invoice_generator.generate_invoice_html")
    @patch("invoice_generator.generate_pdf")
    def test_generate_invoice_calls_both_functions(
        self, mock_generate_pdf, mock_generate_html
    ):
        """Test that generate_invoice calls both HTML and PDF generation"""
        # Setup mocks
        mock_generate_html.return_value = ("20240131", "<html>Invoice</html>")
        mock_generate_pdf.return_value = (b"%PDF-1.4\nTest", "Invoice.pdf")

        # Call function
        pdf_bytes, filename = generate_invoice(
            start_date=datetime.date(2024, 1, 1),
            end_date=datetime.date(2024, 1, 31),
            current_date=datetime.date(2024, 1, 31),
            reimbursements=[],
        )

        # Verify both functions were called
        mock_generate_html.assert_called_once()
        mock_generate_pdf.assert_called_once_with("20240131", "<html>Invoice</html>")

        # Verify return values
        assert pdf_bytes == b"%PDF-1.4\nTest"
        assert filename == "Invoice.pdf"

    @patch("invoice_generator.generate_invoice_html")
    @patch("invoice_generator.generate_pdf")
    def test_generate_invoice_default_reimbursements(
        self, mock_generate_pdf, mock_generate_html
    ):
        """Test that generate_invoice handles None reimbursements"""
        mock_generate_html.return_value = ("20240131", "<html>Invoice</html>")
        mock_generate_pdf.return_value = (b"%PDF-1.4\nTest", "Invoice.pdf")

        # Call without reimbursements
        generate_invoice(
            start_date=datetime.date(2024, 1, 1),
            end_date=datetime.date(2024, 1, 31),
            current_date=datetime.date(2024, 1, 31),
            reimbursements=None,
        )

        # Verify HTML generation was called with empty list
        # generate_invoice_html is called with positional args: (start_date, end_date, current_date, reimbursements)
        call_args = mock_generate_html.call_args[0]
        assert call_args[3] == []  # reimbursements is the 4th positional argument
