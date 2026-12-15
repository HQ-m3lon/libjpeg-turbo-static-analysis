/*
 * Controlled PoC harness for CSA findings in libjpeg-turbo 2.0.1 turbojpeg.c:
 *   - CSA-0405 (turbojpeg.c:691): tjCompress() uninitialized stack read/write
 *     into *jpegSize when pixelSize=2 fails in tjCompress2().
 *   - CSA-0404 (turbojpeg.c:651): tjCompress2() latent dead-branch leak path
 *     when compression setup rejects invalid parameters.
 */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "turbojpeg.h"

#if defined(__clang__) || defined(__GNUC__)
#define NOINLINE __attribute__((noinline))
#else
#define NOINLINE
#endif

NOINLINE static void poison_stack(void) {
  volatile unsigned long scratch[128];
  for (int i = 0; i < 128; i++) {
    scratch[i] = 0xCAFEBABECAFED00DUL;
  }
}

NOINLINE static int invoke_tjcompress(tjhandle h, unsigned char *srcBuf,
                                      unsigned char *jpegBuf,
                                      unsigned long *out_size) {
  return tjCompress(h, srcBuf, 8, 0, 8, /*pixelSize=*/2,
                    jpegBuf, out_size, TJSAMP_420, 85, TJFLAG_NOREALLOC);
}

NOINLINE static int invoke_tjcompress_fresh_stack(tjhandle h, unsigned char *srcBuf,
                                                  unsigned char *jpegBuf,
                                                  unsigned long *out_size) {
  /* Shift stack frame below tjInitCompress() high-water mark without writing to it */
  unsigned char stack_spacer[16384];
  stack_spacer[0] = 1;
  if (stack_spacer[0] == 0) return -99;
  return tjCompress(h, srcBuf, 8, 0, 8, /*pixelSize=*/2,
                    jpegBuf, out_size, TJSAMP_420, 85, TJFLAG_NOREALLOC);
}

int main(void) {
  tjhandle h = tjInitCompress();
  if (!h) {
    fprintf(stderr, "tjInitCompress failed: %s\n", tjGetErrorStr());
    return 2;
  }

  unsigned char srcBuf[16 * 16 * 4];
  unsigned char outBuf[4096];
  unsigned char *jpegBuf = outBuf;
  memset(srcBuf, 0x41, sizeof(srcBuf));
  memset(outBuf, 0x00, sizeof(outBuf));

  /* --- Test 1a: CSA-0405 (turbojpeg.c:691) sentinel stack leak --- */
  const unsigned long SENTINEL = 0xDEADBEEFUL;
  unsigned long out_size = SENTINEL;

  poison_stack();
  int rc1 = invoke_tjcompress(h, srcBuf, jpegBuf, &out_size);

  printf("[TEST CSA-0405] rc=%d sentinel=0x%lx out_size=0x%lx modified=%s\n",
         rc1, SENTINEL, out_size,
         (out_size != SENTINEL) ? "YES (UNINIT OVERWRITE)" : "NO (PRESERVED)");

  /* --- Test 1b: CSA-0405 fresh-stack uninit check for Valgrind Memcheck --- */
  unsigned long out_vg = SENTINEL;
  int rc1b = invoke_tjcompress_fresh_stack(h, srcBuf, jpegBuf, &out_vg);
  if (out_vg == 0x12345678UL) {
    printf("[TEST CSA-0405-VG] unexpected branch hit (rc=%d)\n", rc1b);
  }

  /* --- Test 2: CSA-0404 (turbojpeg.c:651) error path check --- */
  unsigned long size2 = 0;
  int rc2 = tjCompress2(h, srcBuf, 8, 0, 8, TJPF_RGB,
                        &jpegBuf, &size2, /*invalid subsamp*/ -1, 85,
                        TJFLAG_NOREALLOC);
  printf("[TEST CSA-0404] rc=%d tjError=\"%s\" (LSan checks 0 bytes leaked)\n",
         rc2, tjGetErrorStr());

  /* Also trigger invalid quality error path */
  int rc3 = tjCompress2(h, srcBuf, 8, 0, 8, TJPF_RGB,
                        &jpegBuf, &size2, TJSAMP_420, /*invalid qual*/ 101,
                        TJFLAG_NOREALLOC);
  printf("[TEST CSA-0404b] rc=%d tjError=\"%s\"\n",
         rc3, tjGetErrorStr());

  tjDestroy(h);
  return 0;
}
