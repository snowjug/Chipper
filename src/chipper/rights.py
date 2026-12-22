"""Gatekeeper: decide whether a source may be used, before anything is downloaded."""

from __future__ import annotations

import re

_RESTRICTED = re.compile(r"non.?commercial|no.?deriv|\bnc\b|\bnd\b|-nc|-nd", re.IGNORECASE)


class RightsError(Exception):
    pass


def is_reusable_license(license_name: str | None) -> bool:
    """YouTube's Creative Commons option is CC BY, which allows edited reuse with credit."""
    if not license_name:
        return False
    name = license_name.lower()
    return "creative commons" in name and not _RESTRICTED.search(name)


def check_rights(*, is_url: bool, license_name: str | None, permission: str | None) -> str:
    if is_reusable_license(license_name):
        return f"{license_name} (credit required)"
    if permission and permission.strip():
        return f"Declared by you: {permission.strip()}"
    if not is_url:
        return "Local file supplied by you"
    raise RightsError(
        "This video is not published under Creative Commons"
        f" (licence: {license_name or 'standard YouTube licence'}).\n"
        "If you have permission, for example a paid clipping campaign or your own channel,\n"
        'run again with --rights "why you may use it".'
    )
