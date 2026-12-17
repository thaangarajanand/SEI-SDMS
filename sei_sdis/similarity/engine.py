"""Duplicate & document similarity detection engine (SHA-256, Filename, Metadata, TF-IDF Cosine)."""
from __future__ import annotations

from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from sei_sdis.extensions import db
from sei_sdis.models.classification import SimilarityResult
from sei_sdis.models.files import FileRecord


def _norm_stem(filename: str) -> str:
    stem = Path(filename).stem.lower()
    return "".join(ch if ch.isalnum() else " " for ch in stem).strip()


def run_similarity_analysis(
    min_tfidf_threshold: float = 0.65,
    min_filename_threshold: float = 0.78,
) -> dict:
    """Compute exact duplicates (SHA-256) and similar documents (TF-IDF, filename, metadata). Never deletes files."""
    SimilarityResult.query.delete()
    db.session.flush()

    files = FileRecord.query.order_by(FileRecord.id.asc()).all()
    if len(files) < 2:
        db.session.commit()
        return {"exact_duplicates": 0, "similar_documents": 0}

    exact_pairs: set[tuple[int, int]] = set()
    created_exact = 0
    created_similar = 0

    # 1. Exact SHA-256 duplicates
    by_hash: dict[str, list[FileRecord]] = defaultdict(list)
    for f in files:
        if f.sha256_hash:
            by_hash[f.sha256_hash].append(f)

    for _digest, group in by_hash.items():
        if len(group) < 2:
            continue
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                pair = (min(a.id, b.id), max(a.id, b.id))
                exact_pairs.add(pair)
                db.session.add(
                    SimilarityResult(
                        file_a_id=pair[0],
                        file_b_id=pair[1],
                        match_type="exact_duplicate",
                        method="sha256",
                        similarity_score=1.0,
                    )
                )
                created_exact += 1

    # 2. TF-IDF + Cosine similarity on extracted content
    text_files = [f for f in files if f.content and (f.content.extracted_text or "").strip()]
    seen_similar: set[tuple[int, int]] = set()

    if len(text_files) >= 2:
        corpus = [f.content.extracted_text[:40000] for f in text_files]
        try:
            vec = TfidfVectorizer(stop_words="english", max_features=5000)
            matrix = vec.fit_transform(corpus)
            sim_mat = cosine_similarity(matrix)
            for i in range(len(text_files)):
                for j in range(i + 1, len(text_files)):
                    a, b = text_files[i], text_files[j]
                    pair = (min(a.id, b.id), max(a.id, b.id))
                    if pair in exact_pairs:
                        continue
                    score = float(sim_mat[i, j])
                    if score >= min_tfidf_threshold:
                        seen_similar.add(pair)
                        db.session.add(
                            SimilarityResult(
                                file_a_id=pair[0],
                                file_b_id=pair[1],
                                match_type="similar",
                                method="tfidf_cosine",
                                similarity_score=round(min(0.999, score), 4),
                            )
                        )
                        created_similar += 1
        except ValueError:
            pass

    # 3. Filename + metadata similarity for pairs not already matched
    for i in range(len(files)):
        for j in range(i + 1, len(files)):
            a, b = files[i], files[j]
            pair = (min(a.id, b.id), max(a.id, b.id))
            if pair in exact_pairs or pair in seen_similar:
                continue
            name_ratio = SequenceMatcher(None, _norm_stem(a.filename), _norm_stem(b.filename)).ratio()
            same_ext = a.extension == b.extension and bool(a.extension)
            size_sim = 0.0
            if a.file_size and b.file_size:
                size_sim = min(a.file_size, b.file_size) / max(a.file_size, b.file_size)
            meta_score = (0.65 * name_ratio) + (0.20 if same_ext else 0.0) + (0.15 * size_sim)
            if name_ratio >= min_filename_threshold or meta_score >= 0.85:
                method = "filename" if name_ratio >= min_filename_threshold else "metadata"
                db.session.add(
                    SimilarityResult(
                        file_a_id=pair[0],
                        file_b_id=pair[1],
                        match_type="similar",
                        method=method,
                        similarity_score=round(min(0.99, meta_score), 4),
                    )
                )
                created_similar += 1

    db.session.commit()
    return {"exact_duplicates": created_exact, "similar_documents": created_similar}
