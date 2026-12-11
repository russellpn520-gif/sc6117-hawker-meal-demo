"""Resolve server-side scan credentials and free-text coach credentials."""

import sys

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from api_credentials import local_setting, read_api_key, save_windows_key
from i18n import tr


def _cloud_secret(name):
    try:
        return str(st.secrets.get(name, "")).strip()
    except StreamlitSecretNotFoundError:
        return ""


def _local_photo_key(purpose="photo"):
    try:
        key = read_api_key()
    except (OSError, UnicodeError):
        key = ""
    if key or sys.platform != "win32":
        return key
    with st.expander(tr("配置本机 OpenAI 密钥", "Set up a local OpenAI key")):
        with st.form(f"local_openai_key_{purpose}", clear_on_submit=True):
            value = st.text_input("OpenAI API key", type="password", autocomplete="off",
                                  key=f"local_openai_input_{purpose}")
            if st.form_submit_button(tr("保存密钥", "Save key")):
                try:
                    save_windows_key(value)
                except (OSError, ValueError):
                    st.error(tr("密钥未保存，请检查输入或本机凭据管理器。", "Check the key and Windows Credential Manager."))
                else:
                    return value.strip()
    return ""


def photo_api_key(*, public_demo):
    return _team_api_key(public_demo, coach=False)


def coach_api_key(*, public_demo):
    return _team_api_key(public_demo, coach=True)


def _team_api_key(public_demo, *, coach):
    local_only = not public_demo and st.get_option("server.address") in {"127.0.0.1", "::1", "localhost"}
    if local_only:
        key = _local_photo_key("coach" if coach else "photo")
        if not key:
            st.info(tr("请配置 OpenAI 密钥以启用自由提问，快捷问题可以直接使用。", "Set up an OpenAI key for free-text questions. Quick actions are available.")
                    if coach else tr("照片已保存。请配置 OpenAI 密钥，或直接填写菜名。",
                                     "Photo saved. Set up an OpenAI key or enter the food names below."))
        return key

    get_setting = _cloud_secret if public_demo else local_setting
    key = get_setting("OPENAI_API_KEY")
    if not key:
        if coach:
            st.info(tr("自由提问尚未配置，可以先使用快捷问题。", "Free-text questions are not configured yet. Use the quick actions."))
        else:
            st.info(tr("照片已保存。识别服务尚未配置，可先手动记录。",
                       "Photo saved. Scanning has not been configured yet. You can still enter the meal manually."))
    return key
