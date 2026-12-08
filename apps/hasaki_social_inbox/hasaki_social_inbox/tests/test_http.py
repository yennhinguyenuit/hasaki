"""Compatibility entry point for the current Messenger-only signed HTTP suite.

The retired dual-provider suite replaced site_config temporarily. Keep its
documented command safe by delegating to the current isolated fixture suite.
"""
from hasaki_social_inbox.tests.test_messenger_signed_http import run
