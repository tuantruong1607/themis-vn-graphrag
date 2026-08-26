"""Smoke test script to verify environment, Neo4j, Embeddings, and LLM APIs."""

from __future__ import annotations

import logging
import sys

from app.config import get_settings
from app.core.embeddings import EmbeddingsClient
from app.core.llm import LLMClient
from app.core.neo4j_client import Neo4jClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("smoke_test")


def run_smoke_tests() -> bool:
    all_passed = True
    settings = get_settings()

    logger.info("=== 1. Kiểm tra Cấu hình Settings ===")
    try:
        settings.require_runtime_secrets()
        logger.info("✅ Runtime settings hợp lệ:")
        logger.info("   - App Env: %s", settings.app_env.value)
        logger.info("   - Neo4j URI: %s", settings.neo4j_uri)
        logger.info("   - LLM Model: %s", settings.llm_model)
        logger.info("   - Embedding Model: %s (dim=%d)", settings.embedding_model, settings.embedding_dimensions)
    except Exception as exc:
        logger.error("❌ Lỗi cấu hình settings: %s", exc)
        all_passed = False

    logger.info("\n=== 2. Kiểm tra Kết nối Neo4j Database ===")
    try:
        neo4j_client = Neo4jClient(settings=settings)
        if neo4j_client.verify_connectivity():
            logger.info("✅ Kết nối Neo4j thành công!")
            # Query version
            version_res = neo4j_client.execute_query("CALL dbms.components() YIELD name, versions, edition RETURN name, versions[0] AS version, edition")
            if version_res:
                logger.info("   - Neo4j Edition: %s %s (%s)", version_res[0].get("name"), version_res[0].get("version"), version_res[0].get("edition"))
        else:
            logger.error("❌ Không thể kết nối tới Neo4j. Kiểm tra URI, Username, Password trong .env")
            all_passed = False
    except Exception as exc:
        logger.error("❌ Lỗi kiểm tra Neo4j: %s", exc)
        all_passed = False

    logger.info("\n=== 3. Kiểm tra OpenAI Embeddings API ===")
    try:
        embeddings_client = EmbeddingsClient(settings=settings)
        test_text = "Kiểm tra sinh vector embedding cho luật bảo vệ môi trường"
        emb = embeddings_client.embed_query(test_text)
        logger.info("✅ Sinh embedding thành công! Chiều vector: %d (Kỳ vọng: %d)", len(emb), settings.embedding_dimensions)
        if len(emb) != settings.embedding_dimensions:
            logger.warning("⚠️ Chiều vector (%d) khác cấu hình EMBEDDING_DIMENSIONS (%d)", len(emb), settings.embedding_dimensions)
    except Exception as exc:
        logger.error("❌ Lỗi Embeddings API: %s", exc)
        all_passed = False

    logger.info("\n=== 4. Kiểm tra OpenAI LLM API ===")
    try:
        llm_client = LLMClient(settings=settings)
        prompt = "Hãy trả lời đúng 2 từ: 'Hoạt động tốt'"
        res = llm_client.generate(prompt=prompt)
        logger.info("✅ LLM phản hồi thành công: '%s'", res.strip())
    except Exception as exc:
        logger.error("❌ Lỗi LLM API: %s", exc)
        all_passed = False

    logger.info("\n==========================================")
    if all_passed:
        logger.info("🎉 TẤT CẢ CÁC KIỂM TRA ĐỀU THÀNH CÔNG! SẴN SÀNG INGESTION.")
    else:
        logger.warning("⚠️ MỘT SỐ KIỂM TRA CHƯA ĐẠT. XEM CHI TIẾT LOG Ở TRÊN.")
    logger.info("==========================================")

    return all_passed


if __name__ == "__main__":
    success = run_smoke_tests()
    sys.exit(0 if success else 1)
