"""
Кластеризация пользователей по TF-IDF их покупок.

Запуск: python clusterize.py
  - Читает транзакции из bd/transactions.duckdb (или .csv как фоллбек)
  - Считает TF-IDF по 35 категориям, сворачивает в 6 кластеров
  - Пишет результат в bd/targeting.duckdb (user_vectors + user_clusters)
"""

import csv
import json
import os
import subprocess
import tempfile
from collections import defaultdict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_ML_DIR = os.path.dirname(BASE_DIR)
BD_DIR = os.environ.get("BD_DIR", os.path.join(os.path.dirname(_ML_DIR), "bd"))

TRANSACTIONS_DB = os.path.join(BD_DIR, "transactions.duckdb")
TRANSACTIONS_CSV = os.path.join(BD_DIR, "transactions.csv")
TARGETING_DB = os.path.join(BD_DIR, "targeting.duckdb")
IDF_PATH = os.path.join(BASE_DIR, "IDF.json")
CLUSTERS_PATH = os.path.join(BASE_DIR, "clusters.json")

# Пробуем импортировать duckdb; если нет — используем CLI
try:
    import duckdb
    HAS_DUCKDB = True
except ImportError:
    HAS_DUCKDB = False


# ── Загрузка конфигов ────────────────────────────────────────────────────────

def load_config():
    with open(IDF_PATH, encoding="utf-8") as f:
        idf_raw = json.load(f)
    idf = {cat: v["idf"] for cat, v in idf_raw["idf"].items()}

    with open(CLUSTERS_PATH, encoding="utf-8") as f:
        clusters = json.load(f)

    return idf, clusters


# ── Чтение транзакций ────────────────────────────────────────────────────────

def fetch_transactions():
    """Читаем пары (party_rk, category_nm). Сначала пробуем DuckDB, потом CSV."""
    if HAS_DUCKDB and os.path.exists(TRANSACTIONS_DB):
        return _fetch_from_duckdb()
    if os.path.exists(TRANSACTIONS_CSV):
        print("  (fallback: reading from CSV)")
        return _fetch_from_csv()
    raise FileNotFoundError("No transaction source found (neither .duckdb nor .csv)")


def _fetch_from_duckdb():
    con = duckdb.connect(TRANSACTIONS_DB, read_only=True)
    tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
    if not tables:
        raise RuntimeError(f"No tables in {TRANSACTIONS_DB}")

    rows = con.execute(
        f"""SELECT party_rk, category_nm
            FROM {tables[0]}
            WHERE category_nm IS NOT NULL AND category_nm != ''"""
    ).fetchall()
    con.close()
    return rows


def _fetch_from_csv():
    rows = []
    with open(TRANSACTIONS_CSV, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cat = row.get("category_nm", "").strip()
            if cat:
                rows.append((int(row["party_rk"]), cat))
    return rows


# ── TF: доля каждой категории в транзакциях пользователя ─────────────────────

def build_tf(transactions):
    counts = defaultdict(lambda: defaultdict(int))
    for party_rk, cat in transactions:
        counts[party_rk][cat] += 1

    tf = {}
    for pk, cats in counts.items():
        total = sum(cats.values())
        tf[pk] = {c: n / total for c, n in cats.items()}
    return tf


# ── TF-IDF → 6-мерный вектор по кластерам ───────────────────────────────────

def build_cluster_vectors(tf, idf, clusters):
    # Обратный маппинг: категория → кластер
    cat2cluster = {}
    for cl_name, cats in clusters.items():
        for c in cats:
            cat2cluster[c] = cl_name

    cluster_names = list(clusters.keys())
    vectors = {}

    for pk, tf_vec in tf.items():
        vec = {c: 0.0 for c in cluster_names}
        for cat, tf_val in tf_vec.items():
            if cat in idf and cat in cat2cluster:
                vec[cat2cluster[cat]] += tf_val * idf[cat]
        vectors[pk] = vec

    return vectors, cluster_names


# ── Запись результатов в targeting.duckdb ────────────────────────────────────

def save_results(vectors, cluster_names):
    if HAS_DUCKDB:
        _save_via_python(vectors, cluster_names)
    else:
        _save_via_cli(vectors, cluster_names)


def _save_via_python(vectors, cluster_names):
    """Пишем напрямую через duckdb Python-пакет."""
    con = duckdb.connect(TARGETING_DB)

    con.execute("DROP TABLE IF EXISTS user_vectors")
    con.execute("DROP TABLE IF EXISTS user_clusters")

    # Таблица с 6-мерными векторами
    cols_ddl = ", ".join(f'"{c}" DOUBLE' for c in cluster_names)
    con.execute(f"CREATE TABLE user_vectors (party_rk BIGINT PRIMARY KEY, {cols_ddl})")

    placeholders = ", ".join(["?"] * (1 + len(cluster_names)))
    rows = [
        [pk] + [vec[c] for c in cluster_names]
        for pk, vec in vectors.items()
    ]
    con.executemany(f"INSERT INTO user_vectors VALUES ({placeholders})", rows)

    # Таблица с доминирующим кластером
    con.execute("CREATE TABLE user_clusters (party_rk BIGINT PRIMARY KEY, cluster VARCHAR)")
    cluster_rows = [
        [pk, max(cluster_names, key=lambda c: vec[c])]
        for pk, vec in vectors.items()
    ]
    con.executemany("INSERT INTO user_clusters VALUES (?, ?)", cluster_rows)

    con.close()


def _save_via_cli(vectors, cluster_names):
    """Фоллбек: пишем через CSV → duckdb CLI (если Python-пакета нет)."""
    with tempfile.TemporaryDirectory() as tmp:
        vectors_csv = os.path.join(tmp, "vectors.csv")
        clusters_csv = os.path.join(tmp, "clusters.csv")

        # Сохраняем вектора во временный CSV
        with open(vectors_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["party_rk"] + cluster_names)
            for pk, vec in vectors.items():
                w.writerow([pk] + [vec[c] for c in cluster_names])

        # Сохраняем кластеры во временный CSV
        with open(clusters_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["party_rk", "cluster"])
            for pk, vec in vectors.items():
                best = max(cluster_names, key=lambda c: vec[c])
                w.writerow([pk, best])

        # Импортируем в DuckDB через CLI
        sql = f"""
            DROP TABLE IF EXISTS user_vectors;
            DROP TABLE IF EXISTS user_clusters;
            CREATE TABLE user_vectors AS SELECT * FROM read_csv_auto('{vectors_csv.replace(os.sep, "/")}');
            CREATE TABLE user_clusters AS SELECT * FROM read_csv_auto('{clusters_csv.replace(os.sep, "/")}');
        """
        subprocess.run(["duckdb", TARGETING_DB, "-c", sql], check=True)


# ── Точка входа ──────────────────────────────────────────────────────────────

def main():
    print("[clusterize] Loading config...")
    idf, clusters = load_config()

    print("[clusterize] Reading transactions...")
    txns = fetch_transactions()
    print(f"  {len(txns)} rows")

    print("[clusterize] Computing TF per user...")
    tf = build_tf(txns)
    print(f"  {len(tf)} users")

    print("[clusterize] Building 6-dim TF-IDF vectors...")
    vectors, cluster_names = build_cluster_vectors(tf, idf, clusters)

    print("[clusterize] Saving to targeting.duckdb...")
    save_results(vectors, cluster_names)

    print("[clusterize] Done.")


if __name__ == "__main__":
    main()
