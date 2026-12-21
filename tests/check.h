#ifndef GEC_TEST_CHECK_H
#define GEC_TEST_CHECK_H
#include <stdio.h>
#include <stdlib.h>

/* Assertions must run in release builds too. */
#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "%s(%d): failed: %s\n", __FILE__, __LINE__, #condition); \
        exit(EXIT_FAILURE); \
    } \
} while (0)
#endif
