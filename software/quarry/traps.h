/* Toolbox traps that exist in the original 64K ROM. Parameters are pushed
   Pascal-style (first argument deepest). Traps pop their own arguments.
   Per Inside Macintosh Volume I, Toolbox and OS routines preserve D3-D7 and
   A2-A6, and may freely alter D0-D2 and A0-A1 (every inline asm clobbers d2).
   A5 is the ROM's application base and is never used as a compiler register. */
#ifndef QUARRY_TRAPS_H
#define QUARRY_TRAPS_H

typedef struct {
  short what;
  long message;
  long when;
  short where_v;
  short where_h;
  short modifiers;
} EventRecord;

typedef struct {
  short top;
  short left;
  short bottom;
  short right;
} MacRect;

typedef struct {
  long qLink;
  short qType;
  short ioTrap;
  long ioCmdAddr;
  long ioCompletion;
  short ioResult;
  long ioNamePtr;
  short ioVRefNum;
  short ioRefNum;
  unsigned char ioVersNum;
  unsigned char ioPermssn;
  long ioMisc;
  long ioBuffer;
  long ioReqCount;
  long ioActCount;
  short ioPosMode;
  long ioPosOffset;
} IOParam;

typedef char quarry_event_size[(sizeof(EventRecord) == 16) ? 1 : -1];
typedef char quarry_io_size[(sizeof(IOParam) == 50) ? 1 : -1];

static inline char *a5(void) {
  char *p;
  __asm__ volatile("move.l %%a5, %0" : "=a"(p));
  return p;
}

static inline void InitGraf(void *port) {
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA86E" :: "a"(port) : "d0","d1","d2","a0","a1","memory");
}
static inline void InitFonts(void) {
  __asm__ volatile(".short 0xA8FE" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void InitWindows(void) {
  __asm__ volatile(".short 0xA912" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void InitMenus(void) {
  __asm__ volatile(".short 0xA930" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void TEInit(void) {
  __asm__ volatile(".short 0xA9CC" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void InitDialogs(void) {
  __asm__ volatile("clr.l -(%%sp)\n\t.short 0xA97B" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void InitCursor(void) {
  __asm__ volatile(".short 0xA850" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void HideCursor(void) {
  __asm__ volatile(".short 0xA852" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void ShowCursor(void) {
  __asm__ volatile(".short 0xA853" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void FlushEvents(short whichMask, short stopMask) {
  long m = ((long)(unsigned short)stopMask << 16) | (unsigned short)whichMask;
  __asm__ volatile("move.l %0, %%d0\n\t.short 0xA032" :: "d"(m) : "d0","d1","d2","a0","a1","memory");
}
static inline void SystemTask(void) {
  __asm__ volatile(".short 0xA9B4" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void SystemClick(const EventRecord *ev, void *win) {
  __asm__ volatile("move.l %0, -(%%sp)\n\tmove.l %1, -(%%sp)\n\t.short 0xA9B3"
    :: "a"(ev), "a"(win) : "d0","d1","d2","a0","a1","memory");
}
static inline short OpenDeskAcc(const unsigned char *name) {
  short ref;
  __asm__ volatile("clr.w -(%%sp)\n\tmove.l %1, -(%%sp)\n\t.short 0xA9B6\n\tmove.w (%%sp)+, %0"
    : "=d"(ref) : "a"(name) : "d1","d2","a0","a1","memory");
  return ref;
}
static inline void MoreMasters(void) {
  __asm__ volatile(".short 0xA036" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void OpenPort(void *port) {
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA86F" :: "a"(port) : "d0","d1","d2","a0","a1","memory");
}
static inline void SetPort(void *port) {
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA873" :: "a"(port) : "d0","d1","d2","a0","a1","memory");
}
static inline void GetPort(void **port) {
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA874" :: "a"(port) : "d0","d1","d2","a0","a1","memory");
}
static inline void *NewWindow(void *storage, const MacRect *bounds, const unsigned char *title,
                              short vis, short proc, void *behind, short goAway, long refCon) {
  void *w;
  __asm__ volatile(
    "clr.l -(%%sp)\n\t"
    "move.l %1, -(%%sp)\n\t"
    "move.l %2, -(%%sp)\n\t"
    "move.l %3, -(%%sp)\n\t"
    "move.b %4, -(%%sp)\n\t"
    "move.w %5, -(%%sp)\n\t"
    "move.l %6, -(%%sp)\n\t"
    "move.b %7, -(%%sp)\n\t"
    "move.l %8, -(%%sp)\n\t"
    ".short 0xA913\n\t"
    "move.l (%%sp)+, %0"
    : "=a"(w)
    : "a"(storage), "a"(bounds), "a"(title), "d"(vis), "d"(proc), "a"(behind), "d"(goAway), "d"(refCon)
    : "d0","d1","d2","a0","a1","memory");
  return w;
}
static inline void *FrontWindow(void) {
  void *w;
  __asm__ volatile("clr.l -(%%sp)\n\t.short 0xA924\n\tmove.l (%%sp)+, %0"
    : "=a"(w) :: "d0","d1","d2","a0","a1","memory");
  return w;
}
static inline void SelectWindow(void *w) {
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA91F" :: "a"(w) : "d0","d1","d2","a0","a1","memory");
}
static inline short FindWindow(short v, short h, void **which) {
  short part;
  long pt = ((long)(unsigned short)v << 16) | (unsigned short)h;
  __asm__ volatile(
    "clr.w -(%%sp)\n\tmove.l %1, -(%%sp)\n\tmove.l %2, -(%%sp)\n\t.short 0xA92C\n\tmove.w (%%sp)+, %0"
    : "=d"(part) : "d"(pt), "a"(which) : "d1","d2","a0","a1","memory");
  return part;
}
static inline void BeginUpdate(void *w) {
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA922" :: "a"(w) : "d0","d1","d2","a0","a1","memory");
}
static inline void EndUpdate(void *w) {
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA923" :: "a"(w) : "d0","d1","d2","a0","a1","memory");
}
static inline void ExitToShell(void) {
  __asm__ volatile(".short 0xA9F4" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void DrawMenuBar(void) {
  __asm__ volatile(".short 0xA937" ::: "d0","d1","d2","a0","a1","memory");
}
static inline void TextFont(short font) {
  __asm__ volatile("move.w %0, -(%%sp)\n\t.short 0xA887" :: "d"(font) : "d0","d1","d2","a0","a1","memory");
}
static inline void TextSize(short size) {
  __asm__ volatile("move.w %0, -(%%sp)\n\t.short 0xA88A" :: "d"(size) : "d0","d1","d2","a0","a1","memory");
}
static inline void TextMode(short mode) {
  __asm__ volatile("move.w %0, -(%%sp)\n\t.short 0xA889" :: "d"(mode) : "d0","d1","d2","a0","a1","memory");
}
static inline void MoveTo(short h, short v) {
  __asm__ volatile("move.w %0, -(%%sp)\n\tmove.w %1, -(%%sp)\n\t.short 0xA893"
    :: "d"(h), "d"(v) : "d0","d1","d2","a0","a1","memory");
}
static inline void DrawString(const unsigned char *s) {
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA884" :: "a"(s) : "d0","d1","d2","a0","a1","memory");
}
static inline void HiliteMenu(short id) {
  __asm__ volatile("move.w %0, -(%%sp)\n\t.short 0xA938" :: "d"(id) : "d0","d1","d2","a0","a1","memory");
}
static inline void SysBeep(short n) {
  __asm__ volatile("move.w %0, -(%%sp)\n\t.short 0xA9C8" :: "d"(n) : "d0","d1","d2","a0","a1","memory");
}
static inline short NoteAlert(short id) {
  short item;
  __asm__ volatile("clr.w -(%%sp)\n\tmove.w %1, -(%%sp)\n\tclr.l -(%%sp)\n\t.short 0xA987\n\tmove.w (%%sp)+, %0"
    : "=d"(item) : "d"(id) : "d1","d2","a0","a1","memory");
  return item;
}
static inline void *NewPtrClear(long n) {
  void *p;
  __asm__ volatile("move.l %1, %%d0\n\t.short 0xA31E\n\tmove.l %%a0, %0" : "=a"(p) : "d"(n) : "d0","d1","d2","a0","a1","memory");
  return p;
}
static inline long TickCount(void) {
  long r;
  __asm__ volatile("clr.l -(%%sp)\n\t.short 0xA975\n\tmove.l (%%sp)+, %0" : "=d"(r) :: "d1","d2","a0","a1","memory");
  return r;
}
static inline short Button(void) {
  short r;
  __asm__ volatile("clr.w -(%%sp)\n\t.short 0xA974\n\tmove.w (%%sp)+, %0" : "=d"(r) :: "d1","d2","a0","a1","memory");
  return r;
}
static inline void GetKeys(unsigned char *keys) {
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA976" :: "a"(keys) : "d0","d1","d2","a0","a1","memory");
}
static inline void GetMouse(short *v, short *h) {
  short p[2];
  __asm__ volatile("move.l %0, -(%%sp)\n\t.short 0xA972" :: "a"(p) : "d0","d1","d2","a0","a1","memory");
  *v = p[0];
  *h = p[1];
}
static inline short GetNextEvent(short mask, EventRecord *e) {
  short r;
  __asm__ volatile(
    "clr.w -(%%sp)\n\tmove.w %1, -(%%sp)\n\tmove.l %2, -(%%sp)\n\t.short 0xA970\n\tmove.w (%%sp)+, %0"
    : "=d"(r) : "d"(mask), "a"(e) : "d1","d2","a0","a1","memory");
  return r;
}
static inline long GetMenu(short id) {
  long h;
  __asm__ volatile(
    "clr.l -(%%sp)\n\tmove.w %1, -(%%sp)\n\t.short 0xA9BF\n\tmove.l (%%sp)+, %0"
    : "=d"(h) : "d"(id) : "d1","d2","a0","a1","memory");
  return h;
}
static inline long NewMenu(short id, const unsigned char *title) {
  long h;
  __asm__ volatile(
    "clr.l -(%%sp)\n\tmove.w %1, -(%%sp)\n\tmove.l %2, -(%%sp)\n\t.short 0xA931\n\tmove.l (%%sp)+, %0"
    : "=d"(h) : "d"(id), "a"(title) : "d1","d2","a0","a1","memory");
  return h;
}
static inline void AppendMenu(long menu, const unsigned char *items) {
  __asm__ volatile(
    "move.l %0, -(%%sp)\n\tmove.l %1, -(%%sp)\n\t.short 0xA933"
    :: "d"(menu), "a"(items) : "d0","d1","d2","a0","a1","memory");
}
static inline void AddResMenu(long menu, long rtype) {
  __asm__ volatile(
    "move.l %0, -(%%sp)\n\tmove.l %1, -(%%sp)\n\t.short 0xA94D"
    :: "d"(menu), "d"(rtype) : "d0","d1","d2","a0","a1","memory");
}
static inline void GetItem(long menu, short item, unsigned char *name) {
  __asm__ volatile(
    "move.l %0, -(%%sp)\n\tmove.w %1, -(%%sp)\n\tmove.l %2, -(%%sp)\n\t.short 0xA946"
    :: "d"(menu), "d"(item), "a"(name) : "d0","d1","d2","a0","a1","memory");
}
static inline void InsertMenu(long menu) {
  __asm__ volatile(
    "move.l %0, -(%%sp)\n\tclr.w -(%%sp)\n\t.short 0xA935"
    :: "d"(menu) : "d0","d1","d2","a0","a1","memory");
}
static inline long MenuSelect(short v, short h) {
  long r, pt;
  pt = ((long)(unsigned short)v << 16) | (unsigned short)h;
  __asm__ volatile(
    "clr.l -(%%sp)\n\tmove.l %1, -(%%sp)\n\t.short 0xA93D\n\tmove.l (%%sp)+, %0"
    : "=d"(r) : "d"(pt) : "d1","d2","a0","a1","memory");
  return r;
}
static inline long MenuKey(short ch) {
  long r;
  __asm__ volatile(
    "clr.l -(%%sp)\n\tmove.w %1, -(%%sp)\n\t.short 0xA93E\n\tmove.l (%%sp)+, %0"
    : "=d"(r) : "d"(ch) : "d1","d2","a0","a1","memory");
  return r;
}

/* File Manager OS traps: param block in A0, result in D0. Sync (bit 10 clear). */
#define PB(op, param, err) \
  __asm__ volatile("move.l %1, %%a0\n\t.short " #op "\n\tmove.w %%d0, %0" \
    : "=d"(err) : "a"(param) : "a0","d0","d1","d2","a1","memory")

#endif
