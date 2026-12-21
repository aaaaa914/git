#ifndef GEC_DIAGNOSTIC_H
#define GEC_DIAGNOSTIC_H
#include "gec/surface.h"
#include "gec/touch.h"

enum { GEC_TARGETS = 5 };
typedef struct {
    GecPoint targets[GEC_TARGETS], last;
    int radius, count;
    unsigned int visited;
} GecDiagnostic;

int gec_diagnostic_init(GecDiagnostic *d, int width, int height);
void gec_diagnostic_press(GecDiagnostic *d, GecPoint point);
void gec_diagnostic_draw(const GecDiagnostic *d, const GecSurface *s);
#endif
