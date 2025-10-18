import datetime
from unittest.mock import patch, MagicMock, AsyncMock

import pytest

from models.config import EmailConfig
from plugins.email import run, _create_draft, _send_email


@pytest.fixture
def email_config():
    """Fixture for email plugin configuration"""
    return EmailConfig(
        send=False,
        recipient="employer@example.com",
        email_password_secret="EMAIL_PASSWORD",
    )


@pytest.fixture
def mock_file():
    """Fixture for a mock file attachment"""
    file = MagicMock()
    file.filename = "receipt.pdf"
    file.read = AsyncMock(return_value=b"receipt content")
    return file


@pytest.mark.unit
class TestEmailPlugin:
    """Tests for the email plugin"""

    @patch("plugins.email.get_config")
    @patch("plugins.email._create_draft")
    async def test_run_creates_draft_when_send_false(
        self,
        mock_create_draft,
        mock_get_config,
        email_config,
        sample_config,
        sample_invoice_data,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin creates draft when send=False"""
        email_config.send = False
        mock_get_config.return_value = sample_config

        await run(
            plugin_config=email_config,
            invoice=sample_invoice_data,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=[],
        )

        # Verify draft was created
        mock_create_draft.assert_called_once()
        mock_get_config.assert_called()

    @patch("plugins.email.get_config")
    @patch("plugins.email._send_email")
    async def test_run_sends_email_when_send_true(
        self,
        mock_send_email,
        mock_get_config,
        email_config,
        sample_config,
        sample_invoice_data,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that plugin sends email when send=True"""
        email_config.send = True
        mock_get_config.return_value = sample_config

        await run(
            plugin_config=email_config,
            invoice=sample_invoice_data,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=[],
        )

        # Verify email was sent
        mock_send_email.assert_called_once()
        mock_get_config.assert_called()

    @patch("plugins.email.get_config")
    @patch("plugins.email._create_draft")
    @patch("plugins.email.datetime")
    async def test_email_subject_includes_current_month(
        self,
        mock_datetime,
        mock_create_draft,
        mock_get_config,
        email_config,
        sample_config,
        sample_invoice_data,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that email subject includes the current month"""
        email_config.send = False
        mock_get_config.return_value = sample_config

        # Mock the date to January
        mock_datetime.date.today.return_value = datetime.date(2024, 1, 15)

        with patch("plugins.email.datetime.date") as mock_date:
            mock_date.today.return_value = datetime.date(2024, 1, 15)

            await run(
                plugin_config=email_config,
                invoice=sample_invoice_data,
                pdf_bytes=sample_pdf_bytes,
                invoice_filename=sample_invoice_filename,
                files=[],
            )

            # Get the message that was passed to create_draft
            call_args = mock_create_draft.call_args[0]
            msg = call_args[0]

            # Check subject includes "January"
            assert "January" in msg["Subject"]

    @patch("plugins.email.get_config")
    @patch("plugins.email._create_draft")
    async def test_email_includes_invoice_attachment(
        self,
        mock_create_draft,
        mock_get_config,
        email_config,
        sample_config,
        sample_invoice_data,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that email includes the invoice PDF as attachment"""
        email_config.send = False
        mock_get_config.return_value = sample_config

        await run(
            plugin_config=email_config,
            invoice=sample_invoice_data,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=[],
        )

        # Get the message that was passed to create_draft
        call_args = mock_create_draft.call_args[0]
        msg = call_args[0]

        # Check that message has attachments
        assert msg.is_multipart()

        # Find the invoice attachment
        attachments = [
            part
            for part in msg.walk()
            if part.get_content_disposition() == "attachment"
        ]
        assert len(attachments) >= 1

        # Verify invoice filename is in attachments
        attachment_filenames = [part.get_filename() for part in attachments]
        assert any(
            sample_invoice_filename in filename
            for filename in attachment_filenames
            if filename
        )

    @patch("plugins.email.get_config")
    @patch("plugins.email._create_draft")
    async def test_email_includes_additional_file_attachments(
        self,
        mock_create_draft,
        mock_get_config,
        email_config,
        sample_config,
        sample_invoice_data,
        sample_pdf_bytes,
        sample_invoice_filename,
        mock_file,
    ):
        """Test that email includes additional file attachments from reimbursements"""
        email_config.send = False
        mock_get_config.return_value = sample_config

        files = [mock_file]

        await run(
            plugin_config=email_config,
            invoice=sample_invoice_data,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=files,
        )

        # Verify file.read() was called
        mock_file.read.assert_called_once()

        # Get the message
        call_args = mock_create_draft.call_args[0]
        msg = call_args[0]

        # Find all attachments
        attachments = [
            part
            for part in msg.walk()
            if part.get_content_disposition() == "attachment"
        ]

        # Should have invoice + additional file
        assert len(attachments) >= 2

    @patch("plugins.email.get_config")
    @patch("plugins.email._create_draft")
    async def test_email_recipients_from_config(
        self,
        mock_create_draft,
        mock_get_config,
        email_config,
        sample_config,
        sample_invoice_data,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that email recipients come from plugin config"""
        email_config.send = False
        email_config.recipient = "custom@example.com"
        mock_get_config.return_value = sample_config

        await run(
            plugin_config=email_config,
            invoice=sample_invoice_data,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=[],
        )

        # Get the message
        call_args = mock_create_draft.call_args[0]
        msg = call_args[0]

        # Check recipient
        assert "custom@example.com" in msg["To"]

    @patch("plugins.email.get_config")
    @patch("plugins.email._create_draft")
    async def test_email_sender_from_config(
        self,
        mock_create_draft,
        mock_get_config,
        email_config,
        sample_config,
        sample_invoice_data,
        sample_pdf_bytes,
        sample_invoice_filename,
    ):
        """Test that email sender comes from employee config"""
        email_config.send = False
        mock_get_config.return_value = sample_config
        sample_config.employee.email = "sender@example.com"

        await run(
            plugin_config=email_config,
            invoice=sample_invoice_data,
            pdf_bytes=sample_pdf_bytes,
            invoice_filename=sample_invoice_filename,
            files=[],
        )

        # Get the message
        call_args = mock_create_draft.call_args[0]
        msg = call_args[0]

        # Check sender
        assert msg["From"] == "sender@example.com"


@pytest.mark.unit
class TestCreateDraft:
    """Tests for the _create_draft function"""

    @patch("plugins.email.get_config")
    @patch("plugins.email.imaplib.IMAP4_SSL")
    @patch("plugins.email.os.getenv")
    @patch("plugins.email.base64.b64decode")
    def test_create_draft_connects_to_imap(
        self, mock_b64decode, mock_getenv, mock_imap, mock_get_config, sample_config
    ):
        """Test that create_draft connects to Gmail IMAP"""
        mock_get_config.return_value = sample_config
        mock_getenv.return_value = "encoded_password"
        mock_b64decode.return_value = b"decoded_password"

        mock_imap_instance = MagicMock()
        mock_imap.return_value = mock_imap_instance

        msg = MagicMock()
        msg.as_string.return_value = "email content"

        _create_draft(msg, "EMAIL_PASSWORD")

        # Verify IMAP connection
        mock_imap.assert_called_once_with("imap.gmail.com")
        mock_imap_instance.login.assert_called_once_with(
            sample_config.employee.email, "decoded_password"
        )
        mock_imap_instance.append.assert_called_once()
        mock_imap_instance.logout.assert_called_once()


@pytest.mark.unit
class TestSendEmail:
    """Tests for the _send_email function"""

    @patch("plugins.email.get_config")
    @patch("plugins.email.smtplib.SMTP_SSL")
    @patch("plugins.email.os.getenv")
    @patch("plugins.email.base64.b64decode")
    def test_send_email_connects_to_smtp(
        self, mock_b64decode, mock_getenv, mock_smtp, mock_get_config, sample_config
    ):
        """Test that send_email connects to Gmail SMTP"""
        mock_get_config.return_value = sample_config
        mock_getenv.return_value = "encoded_password"
        mock_b64decode.return_value = b"decoded_password"

        mock_smtp_instance = MagicMock()
        mock_smtp.return_value = mock_smtp_instance

        msg = MagicMock()

        _send_email(msg, "EMAIL_PASSWORD")

        # Verify SMTP connection
        mock_smtp.assert_called_once_with("smtp.gmail.com", 465)
        mock_smtp_instance.login.assert_called_once_with(
            sample_config.employee.email, "decoded_password"
        )
        mock_smtp_instance.send_message.assert_called_once_with(msg)
        mock_smtp_instance.quit.assert_called_once()

    @patch("plugins.email.get_config")
    @patch("plugins.email.smtplib.SMTP_SSL")
    @patch("plugins.email.os.getenv")
    @patch("plugins.email.base64.b64decode")
    def test_send_email_uses_correct_password_env(
        self, mock_b64decode, mock_getenv, mock_smtp, mock_get_config, sample_config
    ):
        """Test that send_email uses the correct environment variable for password"""
        mock_get_config.return_value = sample_config
        mock_getenv.return_value = "encoded_password"
        mock_b64decode.return_value = b"decoded_password"

        mock_smtp_instance = MagicMock()
        mock_smtp.return_value = mock_smtp_instance

        msg = MagicMock()

        _send_email(msg, "CUSTOM_PASSWORD_ENV")

        # Verify correct env variable was accessed
        mock_getenv.assert_called_once_with("CUSTOM_PASSWORD_ENV")
