"""Email sender abstraction and implementations (Gmail SMTP, Console, InMemory)."""

from dataclasses import dataclass, field
from email.message import EmailMessage as StdEmailMessage
import logging
import smtplib
from typing import Protocol

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailMessage:
    """Value object representing an outbound email."""

    to_email: str
    subject: str
    body: str


class EmailSender(Protocol):
    """Strategy protocol for dispatching emails."""

    def send(self, message: EmailMessage) -> None:
        """Send an email message."""
        ...


@dataclass
class InMemoryEmailSender:
    """Test double that captures sent emails in memory."""

    sent_messages: list[EmailMessage] = field(default_factory=list)

    def send(self, message: EmailMessage) -> None:
        self.sent_messages.append(message)


class ConsoleEmailSender:
    """Development email sender that logs emails to stdout/logger."""

    def send(self, message: EmailMessage) -> None:
        logger.info(
            "ConsoleEmailSender -> To: %s | Subject: %s | Body: %s",
            message.to_email,
            message.subject,
            message.body,
        )


class SmtpGmailSender:
    """Production email sender using Gmail SMTP with STARTTLS."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        from_email: str,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._from_email = from_email

    def send(self, message: EmailMessage) -> None:
        mime_msg = StdEmailMessage()
        mime_msg["From"] = self._from_email
        mime_msg["To"] = message.to_email
        mime_msg["Subject"] = message.subject
        mime_msg.set_content(message.body)

        with smtplib.SMTP(self._host, self._port, timeout=15) as server:
            server.starttls()
            server.login(self._username, self._password)
            server.send_message(mime_msg)
