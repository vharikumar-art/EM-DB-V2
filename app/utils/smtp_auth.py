import smtplib


def authenticate_smtp(
    server: smtplib.SMTP,
    email: str,
    password: str,
    *,
    prefer_plain: bool = False,
) -> None:
    if prefer_plain:
        server.ehlo_or_helo_if_needed()
        auth_methods = server.esmtp_features.get("auth", "").upper().split()
        if "PLAIN" in auth_methods:
            response = f"\0{email}\0{password}"
            server.auth("PLAIN", lambda _challenge=None: response)
            return

    server.login(email, password)
