/* Freestanding 68000 image: the C compiler emits these for struct copies. */
typedef unsigned long size_t;

void *memcpy(void *d, const void *s, size_t n) {
  unsigned char *dd = (unsigned char *)d;
  const unsigned char *ss = (const unsigned char *)s;
  while (n--) *dd++ = *ss++;
  return d;
}
void *memset(void *d, int c, size_t n) {
  unsigned char *dd = (unsigned char *)d;
  while (n--) *dd++ = (unsigned char)c;
  return d;
}
void *memmove(void *d, const void *s, size_t n) {
  unsigned char *dd = (unsigned char *)d;
  const unsigned char *ss = (const unsigned char *)s;
  if (dd < ss) {
    while (n--) *dd++ = *ss++;
  } else {
    dd += n;
    ss += n;
    while (n--) *--dd = *--ss;
  }
  return d;
}
