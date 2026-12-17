"""Optional local AI (Colibrì) package."""
from sei_sdis.ai.client import AIConfig, ColibriClient, load_ai_config
from sei_sdis.ai.manager import cancel_ai_job, get_ai_job_status, get_system_memory_status, submit_ai_batch_job
from sei_sdis.ai.tasks import ai_classify_file, compare_documents, summarize_file

__all__ = [
    "AIConfig",
    "ColibriClient",
    "ai_classify_file",
    "cancel_ai_job",
    "compare_documents",
    "get_ai_job_status",
    "get_system_memory_status",
    "load_ai_config",
    "submit_ai_batch_job",
    "summarize_file",
]
