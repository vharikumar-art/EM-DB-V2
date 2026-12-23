import smtplib
import unittest
from unittest.mock import Mock, patch

from app.email_accounts.service import _smtp_login_check


class SmtpTlsModeTests(unittest.TestCase):
    @patch("app.email_accounts.service.smtplib.SMTP_SSL")
    @patch("app.email_accounts.service.smtplib.SMTP")
    def test_port_465_uses_implicit_tls(self, smtp, smtp_ssl):
        server = Mock()
        smtp_ssl.return_value = server

        _smtp_login_check("smtp.zoho.in", 465, "sender@example.com", "secret", True)

        smtp.assert_not_called()
        smtp_ssl.assert_called_once_with("smtp.zoho.in", 465, timeout=10)
        server.starttls.assert_not_called()
        server.login.assert_called_once_with("sender@example.com", "secret")
        server.close.assert_called_once_with()
        server.quit.assert_not_called()

    @patch("app.email_accounts.service.smtplib.SMTP_SSL")
    @patch("app.email_accounts.service.smtplib.SMTP")
    def test_port_587_uses_starttls(self, smtp, smtp_ssl):
        server = Mock()
        smtp.return_value = server

        _smtp_login_check("smtp.gmail.com", 587, "sender@example.com", "secret", True)

        smtp.assert_called_once_with("smtp.gmail.com", 587, timeout=10)
        smtp_ssl.assert_not_called()
        server.starttls.assert_called_once_with()
        self.assertEqual(server.ehlo.call_count, 2)
        server.close.assert_called_once_with()

    @patch("app.email_accounts.service.smtplib.SMTP_SSL")
    def test_disconnect_during_login_closes_socket_and_preserves_error(self, smtp_ssl):
        server = Mock()
        server.login.side_effect = smtplib.SMTPServerDisconnected(
            "please run connect() first"
        )
        smtp_ssl.return_value = server

        with self.assertRaisesRegex(
            smtplib.SMTPServerDisconnected, "please run connect\\(\\) first"
        ):
            _smtp_login_check(
                "smtp.rediffmail.com", 465, "sender@example.com", "secret", True
            )

        server.close.assert_called_once_with()

    @patch("app.email_accounts.service.smtplib.SMTP_SSL")
    def test_rediff_prefers_plain_auth_when_server_advertises_it(self, smtp_ssl):
        server = Mock()
        server.esmtp_features = {"auth": "PLAIN LOGIN CRAM-MD5"}
        smtp_ssl.return_value = server

        _smtp_login_check(
            "smtp.rediffmail.com",
            465,
            "sender@example.com",
            "secret",
            True,
            prefer_plain_auth=True,
        )

        assert server.auth.call_args.args[0] == "PLAIN"
        assert server.auth.call_args.args[1]() == "\0sender@example.com\0secret"
        server.login.assert_not_called()
        server.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()