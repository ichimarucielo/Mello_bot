import logging
import re
from collections.abc import Mapping

import streamlit as st


logger = logging.getLogger(__name__)
_USERNAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{2,63}\Z")


def authenticated_username(headers: Mapping[str, str]) -> str | None:
    username = headers.get("X-Authenticated-User", "").strip()
    if not _USERNAME_PATTERN.fullmatch(username):
        return None
    return username


def require_proxy_login() -> str:
    headers = st.context.headers
    username = authenticated_username(headers)
    if username is None:
        proxy_header = next(
            (
                value
                for key, value in headers.items()
                if key.casefold() == "x-authenticated-user"
            ),
            "",
        )
        logger.warning(
            "Blocked Streamlit session: proxy identity header present=%s valid=%s",
            bool(proxy_header),
            bool(_USERNAME_PATTERN.fullmatch(proxy_header.strip())),
        )
        with st.container(border=True):
            st.title("Acesso protegido")
            st.info(
                "Abra o endereço HTTPS do piloto e entre com a conta individual "
                "fornecida para você."
            )
        st.stop()
    return username
