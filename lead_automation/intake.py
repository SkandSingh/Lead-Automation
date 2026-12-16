import re
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Contact(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(None, max_length=100)
    email: str | None = Field(None, max_length=254)
    phone: str | None = Field(None, max_length=30)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if not value:
            return None
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("invalid email address")
        return value.casefold()

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str | None) -> str | None:
        if not value:
            return None
        number = re.sub(r"[\s().-]", "", value)
        if not re.fullmatch(r"\+[1-9][0-9]{7,14}", number):
            raise ValueError("use an international phone number starting with +")
        return number


@dataclass(frozen=True)
class LeadEvent:
    source: str
    event_id: str
    message: str
    contact: Contact
    sender_id: str | None = None

    def identities(self) -> dict[str, str]:
        identifiers = {
            "email": self.contact.email,
            "phone": self.contact.phone,
            "instagram": self.sender_id,
        }
        return {kind: value for kind, value in identifiers.items() if value}


class WebsitePayload(Contact):
    submission_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=8000)

    def normalize(self) -> LeadEvent:
        contact = Contact(name=self.name, email=self.email, phone=self.phone)
        return LeadEvent("website", self.submission_id, self.message, contact)


class InstagramPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    event_id: str = Field(min_length=1, max_length=128)
    sender_id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=8000)
    contact: Contact = Field(default_factory=Contact)

    def normalize(self) -> LeadEvent:
        return LeadEvent("instagram", self.event_id, self.text, self.contact, self.sender_id)
