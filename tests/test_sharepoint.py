"""Integração opcional: sem credenciais no código e sem rede por padrão."""
import os

import pytest


@pytest.mark.skipif(
    os.getenv("MELLO_TEST_SHAREPOINT") != "1",
    reason="SharePoint opcional: exige opt-in e credenciais externas de teste.",
)
def test_sharepoint_connection():
    names = ("MELLO_SHAREPOINT_SITE_URL", "MELLO_SHAREPOINT_USERNAME", "MELLO_SHAREPOINT_PASSWORD")
    if not all(os.getenv(name) for name in names):
        pytest.skip("Credenciais externas do SharePoint não configuradas.")
    credentials = pytest.importorskip("office365.runtime.auth.user_credential")
    client = pytest.importorskip("office365.sharepoint.client_context")
    context = client.ClientContext(os.environ["MELLO_SHAREPOINT_SITE_URL"]).with_credentials(
        credentials.UserCredential(
            os.environ["MELLO_SHAREPOINT_USERNAME"],
            os.environ["MELLO_SHAREPOINT_PASSWORD"],
        )
    )
    web = context.web
    context.load(web)
    context.execute_query()
    assert web.properties.get("Title")
