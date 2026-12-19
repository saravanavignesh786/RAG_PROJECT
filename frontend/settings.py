from __future__ import annotations

import streamlit as st

from backend.llm import LLMError, chat_completion
from config import get_settings, reload_settings, update_env
from frontend.ui import page_header, stat_card


def render(service) -> None:
    page_header("Settings", "Configure LLM, retrieval, embeddings, OCR, and appearance.")

    current = get_settings()
    with st.container(border=True):
        st.subheader("Current configuration")
        values = current.masked_dict()
        cols = st.columns(5)
        for i, (label, value) in enumerate(values.items()):
            with cols[i % 5]:
                st.caption(label)
                st.code(str(value), language="text")

    with st.container(border=True):
        st.subheader("Edit settings")
        st.caption("API keys are stored only in `.env`. Leave a key field blank to keep the existing value.")
        with st.form("settings_form"):
            st.markdown("**LLM**")
            llm_col1, llm_col2 = st.columns(2)
            provider_options = ["auto", "groq", "openai", "custom", "none"]
            provider = llm_col1.selectbox(
                "LLM provider", provider_options,
                index=provider_options.index(current.llm_provider) if current.llm_provider in provider_options else 0,
            )
            llm_col2.text_input("Resolved provider", value=current.provider or "none", disabled=True)

            key1, key2 = st.columns(2)
            groq_key = key1.text_input("Groq API key", type="password", value="", placeholder="Leave blank to keep current key")
            openai_key = key2.text_input("OpenAI API key", type="password", value="", placeholder="Leave blank to keep current key")
            model1, model2 = st.columns(2)
            groq_model = model1.text_input("Groq model", value=current.groq_model or "openai/gpt-oss-20b")
            openai_model = model2.text_input("OpenAI model", value=current.openai_model or "gpt-4o-mini")
            custom1, custom2 = st.columns(2)
            custom_base = custom1.text_input("Custom base URL", value=current.custom_base_url or "")
            custom_model = custom2.text_input("Custom model", value=current.custom_model or "")

            st.markdown("**Retrieval & generation**")
            r1, r2, r3 = st.columns(3)
            chunk_size = r1.number_input("Chunk size", 200, 4000, current.chunk_size, step=50)
            chunk_overlap = r2.number_input("Chunk overlap", 0, 1000, current.chunk_overlap, step=25)
            top_k = r3.number_input("Top-K results", 1, 20, current.top_k)
            g1, g2, g3 = st.columns(3)
            threshold = g1.slider("Similarity threshold", 0.0, 1.0, float(current.similarity_threshold), 0.01,
                                  help="Lower values return more context. 0.05–0.10 is recommended for local embeddings.")
            temperature = g2.slider("Temperature", 0.0, 1.0, float(current.temperature), 0.05)
            max_tokens = g3.number_input("Max tokens", 200, 16000, current.max_tokens, step=200,
                                         help="Higher values help reasoning models produce a final answer.")

            st.markdown("**Embeddings, uploads & appearance**")
            e1, e2, e3 = st.columns(3)
            emb_options = ["sentence_transformers", "openai", "hash", "auto"]
            embedding_provider = e1.selectbox(
                "Embedding backend", emb_options,
                index=emb_options.index(current.embedding_provider) if current.embedding_provider in emb_options else 0,
            )
            st_model = e2.text_input("Sentence-transformer model", value=current.sentence_transformer_model)
            oa_model = e3.text_input("OpenAI embedding model", value=current.openai_embedding_model)
            u1, u2, u3 = st.columns(3)
            max_file_mb = u1.number_input("Max file size (MB)", 1, 200, current.max_file_size_mb)
            ocr_enabled = u2.checkbox("Enable OCR", value=current.ocr_enabled)
            ocr_language = u3.text_input("OCR language", value=current.ocr_language or "eng")
            theme = st.selectbox("Theme", ["light", "dark"], index=1 if current.theme == "dark" else 0)

            submitted = st.form_submit_button("Save settings", type="primary")

        if submitted:
            updates = {
                "LLM_PROVIDER": provider,
                "GROQ_MODEL": groq_model.strip() or "openai/gpt-oss-20b",
                "OPENAI_MODEL": openai_model.strip() or "gpt-4o-mini",
                "CUSTOM_LLM_BASE_URL": custom_base.strip(),
                "CUSTOM_LLM_MODEL": custom_model.strip(),
                "EMBEDDING_PROVIDER": embedding_provider,
                "SENTENCE_TRANSFORMER_MODEL": st_model.strip() or "sentence-transformers/all-MiniLM-L6-v2",
                "OPENAI_EMBEDDING_MODEL": oa_model.strip() or "text-embedding-3-small",
                "CHUNK_SIZE": int(chunk_size),
                "CHUNK_OVERLAP": int(chunk_overlap),
                "TOP_K": int(top_k),
                "SIMILARITY_THRESHOLD": f"{float(threshold):.3f}",
                "TEMPERATURE": f"{float(temperature):.2f}",
                "MAX_TOKENS": int(max_tokens),
                "MAX_FILE_SIZE_MB": int(max_file_mb),
                "OCR_ENABLED": "true" if ocr_enabled else "false",
                "OCR_LANGUAGE": ocr_language.strip() or "eng",
                "THEME": theme,
            }
            if groq_key.strip():
                updates["GROQ_API_KEY"] = groq_key.strip()
            if openai_key.strip():
                updates["OPENAI_API_KEY"] = openai_key.strip()
            try:
                update_env(updates)
                reload_settings()
                st.cache_resource.clear()
                st.success("Settings saved. The app will reload with the new configuration.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save settings: {exc}")

    with st.container(border=True):
        st.subheader("Chat repair")
        st.caption("Use these presets if chat returns 'information not found' or an empty answer.")
        p1, p2 = st.columns(2)
        if p1.button("Apply safe retrieval defaults", use_container_width=True):
            update_env({
                "SIMILARITY_THRESHOLD": "0.08",
                "TOP_K": "6",
                "TEMPERATURE": "0.2",
                "MAX_TOKENS": "3000",
                "CHUNK_SIZE": "900",
                "CHUNK_OVERLAP": "150",
            })
            reload_settings()
            st.cache_resource.clear()
            st.success("Safe retrieval settings applied.")
            st.rerun()
        if p2.button("Test LLM connection", use_container_width=True):
            try:
                answer = chat_completion(
                    [{"role": "user", "content": "Reply with only the word OK."}],
                    settings=get_settings(), temperature=0.0, max_tokens=64,
                )
                st.success(f"Request succeeded. Response length: {len(answer)} characters.")
            except LLMError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Connection test failed: {exc}")

    with st.container(border=True):
        st.subheader("Data")
        c1, c2, c3 = st.columns(3)
        with c1:
            stat_card("Vector chunks", service.vector_store.size, "FAISS index")
        with c2:
            stat_card("Ready documents", len(service.db.list_documents(status="ready")), "Indexed PDFs")
        with c3:
            stat_card("API key", "Configured" if get_settings().is_configured else "Missing", current.provider or "none")
        st.caption("Delete data/vector_db and reprocess documents if you change embedding models or chunk sizes significantly.")
