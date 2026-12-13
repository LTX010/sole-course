/* Single-threaded in-memory sales reporting through SQLite prepared statements. */

#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include "sqlite3.h"

static uint64_t next_random(uint64_t *state) {
    uint64_t value = (*state += UINT64_C(0x9e3779b97f4a7c15));
    value = (value ^ (value >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    value = (value ^ (value >> 27)) * UINT64_C(0x94d049bb133111eb);
    return value ^ (value >> 31);
}

static int parse_unsigned(const char *text, uint64_t limit, uint64_t *value) {
    char *end;
    errno = 0;
    if (text[0] < '0' || text[0] > '9')
        return 0;
    uintmax_t number = strtoumax(text, &end, 10);
    if (errno != 0 || *end != '\0' || number > limit)
        return 0;
    *value = (uint64_t)number;
    return 1;
}

static int bind_values(sqlite3_stmt *stmt, const int *values, int count) {
    for (int i = 0; i < count; ++i) {
        int rc = sqlite3_bind_int(stmt, i + 1, values[i]);
        if (rc != SQLITE_OK)
            return rc;
    }
    return SQLITE_OK;
}

static int populate_sales(sqlite3 *db, uint64_t seed, int rows) {
    static const char schema[] =
        "CREATE TABLE sales (category INTEGER, channel INTEGER, units INTEGER,"
        " unit_price INTEGER, discount INTEGER, flags INTEGER);"
        "BEGIN;";
    static const char insert_sql[] = "INSERT INTO sales VALUES (?1,?2,?3,?4,?5,?6)";
    int rc = sqlite3_exec(db, schema, NULL, NULL, NULL);
    if (rc != SQLITE_OK)
        return rc;

    sqlite3_stmt *insert = NULL;
    rc = sqlite3_prepare_v2(db, insert_sql, -1, &insert, NULL);
    if (rc != SQLITE_OK)
        return rc;

    for (int row = 0; row < rows; ++row) {
        int category = (int)(next_random(&seed) % 32);
        int channel = (int)(next_random(&seed) % 8);
        int units = 1 + (int)(next_random(&seed) % 30);
        int price = 199 + (int)(next_random(&seed) % 19802);
        int discount = (int)(next_random(&seed) % 31);
        int flags = (int)(next_random(&seed) & UINT64_C(6));
        if (next_random(&seed) % 11 == 0)
            flags |= 1;

        int values[] = {category, channel, units, price, discount, flags};
        rc = bind_values(insert, values, 6);
        if (rc != SQLITE_OK)
            break;
        rc = sqlite3_step(insert);
        if (rc != SQLITE_DONE)
            break;
        rc = sqlite3_reset(insert);
        if (rc != SQLITE_OK)
            break;
    }
    int finalize_rc = sqlite3_finalize(insert);
    if (rc != SQLITE_OK)
        return rc;
    if (finalize_rc != SQLITE_OK)
        return finalize_rc;
    return sqlite3_exec(db, "COMMIT", NULL, NULL, NULL);
}

static int run_reports(sqlite3 *db, uint64_t seed, int repetitions, uint64_t *checksum) {
    static const char report_sql[] =
        "SELECT count(*),"
        "       coalesce(sum(CASE WHEN (flags & 1) <> 0 THEN -units ELSE units END), 0),"
        "       coalesce(sum(CASE"
        "         WHEN (flags & 1) <> 0 THEN -units * unit_price"
        "         WHEN (flags & 2) <> 0 AND category BETWEEN ?1 AND ?2"
        "           THEN units * (unit_price - unit_price * discount / 100)"
        "         WHEN (flags & 4) <> 0 THEN units * (unit_price - unit_price / 20)"
        "         ELSE units * unit_price END), 0),"
        "       coalesce(sum(CASE WHEN discount >= ?3 THEN units * unit_price ELSE 0 END), 0)"
        " FROM sales WHERE channel <> ?4 AND units >= ?5";
    sqlite3_stmt *report = NULL;
    int rc = sqlite3_prepare_v2(db, report_sql, -1, &report, NULL);
    if (rc != SQLITE_OK)
        return rc;

    uint64_t query_state = seed ^ UINT64_C(0x6a09e667f3bcc909);
    for (int repetition = 0; repetition < repetitions; ++repetition) {
        int first_category = (int)(next_random(&query_state) % 16);
        int last_category = first_category + 7 + (int)(next_random(&query_state) % 9);
        int min_discount = (int)(next_random(&query_state) % 31);
        int excluded_channel = (int)(next_random(&query_state) % 8);
        int min_units = 1 + (int)(next_random(&query_state) % 5);
        int values[] = {first_category, last_category, min_discount, excluded_channel, min_units};
        rc = bind_values(report, values, 5);
        if (rc != SQLITE_OK)
            break;
        rc = sqlite3_step(report);
        if (rc != SQLITE_ROW)
            break;
        for (int field = 0; field < 4; ++field) {
            *checksum ^= (uint64_t)sqlite3_column_int64(report, field);
            *checksum *= UINT64_C(1099511628211);
        }
        rc = sqlite3_step(report);
        if (rc != SQLITE_DONE)
            break;
        rc = sqlite3_reset(report);
        if (rc != SQLITE_OK)
            break;
    }
    int finalize_rc = sqlite3_finalize(report);
    return rc == SQLITE_OK ? finalize_rc : rc;
}

int main(int argc, char **argv) {
    uint64_t seed = 1;
    uint64_t rows = 120000;
    uint64_t repetitions = 30;
    if (argc != 1 &&
        (argc != 4 || !parse_unsigned(argv[1], UINT64_MAX, &seed) ||
         !parse_unsigned(argv[2], 1000000, &rows) || rows == 0 ||
         !parse_unsigned(argv[3], 10000, &repetitions) || repetitions == 0)) {
        fprintf(stderr, "Usage: %s [seed rows repetitions]\n", argv[0]);
        return EXIT_FAILURE;
    }

    sqlite3 *db = NULL;
    uint64_t checksum = UINT64_C(14695981039346656037);
    int rc = sqlite3_open(":memory:", &db);
    const char *phase = "opening database";
    if (rc == SQLITE_OK) {
        phase = "loading sales";
        rc = populate_sales(db, seed, (int)rows);
    }
    if (rc == SQLITE_OK) {
        phase = "executing reports";
        rc = run_reports(db, seed, (int)repetitions, &checksum);
    }
    if (rc != SQLITE_OK)
        fprintf(stderr, "SQLite error while %s (%d): %s\n", phase, rc,
                db == NULL ? sqlite3_errstr(rc) : sqlite3_errmsg(db));

    int close_rc = sqlite3_close(db);
    if (close_rc != SQLITE_OK) {
        fprintf(stderr, "SQLite error while closing database (%d): %s\n", close_rc,
                sqlite3_errstr(close_rc));
        return EXIT_FAILURE;
    }
    if (rc != SQLITE_OK)
        return EXIT_FAILURE;
    if (printf("%016" PRIx64 "\n", checksum) < 0 || fflush(stdout) == EOF)
        return EXIT_FAILURE;
    return EXIT_SUCCESS;
}
