#include "game.h"
#include "traps.h"

#define MENU_APPLE 1
#define MENU_FILE  256

#define IN_MENUBAR   1
#define IN_SYSWINDOW 2
#define IN_CONTENT   3

#define EVT_MOUSEDOWN 1
#define EVT_KEYDOWN   3
#define EVT_AUTOKEY   5
#define EVT_UPDATE    6
#define EVT_ACTIVATE  8
#define CMD_KEY       0x0100

static void *game_win;
static long apple_menu;
static unsigned char key_prev[16];
static short last_h = -9999, last_v = -9999;
static short mouse_look_on = 1;
static short cursor_shown = 1;
static Game *G;
static unsigned char *savebuf;
static unsigned char *fb;
static short stride;
static unsigned char savename[] = "\012QuarrySave";
static const unsigned char wtitle[] = "\006Quarry";

static void show_arrow(void) {
  if (!cursor_shown) {
    InitCursor();
    cursor_shown = 1;
  }
}

static void hide_arrow(void) {
  if (cursor_shown) {
    HideCursor();
    cursor_shown = 0;
  }
}

static int keydown(const unsigned char *k, int code) {
  return (k[code >> 3] >> (code & 7)) & 1;
}

static void center_mouse(void) {
  /* Absolute stores to RawMouse/MTemp/Mouse + CrsrNew so look stays continuous. */
  __asm__ volatile(
    "move.w %0, 0x828\n\t"
    "move.w %1, 0x82A\n\t"
    "move.w %0, 0x82C\n\t"
    "move.w %1, 0x82E\n\t"
    "move.w %0, 0x830\n\t"
    "move.w %1, 0x832\n\t"
    "move.b #255, 0x8CE"
    :: "d"((short)CY), "d"((short)CX) : "memory");
}

static short file_op(void (*which)(IOParam *, short *), IOParam *io) {
  short err = 0;
  which(io, &err);
  return err;
}

static void op_create(IOParam *io, short *err) { PB(0xA008, io, *err); }
static void op_open(IOParam *io, short *err) { PB(0xA000, io, *err); }
static void op_close(IOParam *io, short *err) { PB(0xA001, io, *err); }
static void op_read(IOParam *io, short *err) { PB(0xA002, io, *err); }
static void op_write(IOParam *io, short *err) { PB(0xA003, io, *err); }
static void op_seteof(IOParam *io, short *err) { PB(0xA012, io, *err); }
static void op_flush(IOParam *io, short *err) { PB(0xA013, io, *err); }

static void io_name(IOParam *io) {
  memset(io, 0, sizeof *io);
  io->ioNamePtr = (long)savename;
  io->ioVRefNum = 0;
  io->ioPermssn = 3;
  io->ioPosMode = 1;
}

/* 0 when a valid save was applied. Missing and corrupt files both fail. */
static int load_save(int beep_on_fail) {
  IOParam io;
  short err;
  io_name(&io);
  err = file_op(op_open, &io);
  if (err) {
    if (beep_on_fail) SysBeep(8);
    return -1;
  }
  io.ioBuffer = (long)savebuf;
  io.ioReqCount = SAVE_BYTES;
  io.ioPosMode = 1;
  io.ioPosOffset = 0;
  err = file_op(op_read, &io);
  file_op(op_close, &io);
  if (err || save_import(G, savebuf, SAVE_BYTES)) {
    if (beep_on_fail) SysBeep(8);
    return -1;
  }
  return 0;
}

static void store_save(void) {
  IOParam io;
  short err;
  save_export(G, savebuf);
  io_name(&io);
  err = file_op(op_create, &io);
  io_name(&io);
  err = file_op(op_open, &io);
  if (err) { SysBeep(8); return; }
  io.ioMisc = (long)SAVE_BYTES;
  err = file_op(op_seteof, &io);
  io.ioBuffer = (long)savebuf;
  io.ioReqCount = SAVE_BYTES;
  io.ioPosMode = 1;
  io.ioPosOffset = 0;
  err = file_op(op_write, &io);
  file_op(op_close, &io);
  io_name(&io);
  io.ioNamePtr = 0;
  file_op(op_flush, &io);
  if (err) SysBeep(8);
}

static void setup_menus(void) {
  /* Standard Inside Macintosh Menu Manager setup (same as Missile 2.3):
     load MENU 1 (Apple) + AddResMenu('DRVR') and MENU 256 (File),
     insert both into the MenuList, and call DrawMenuBar(). */
  long file_menu;
  apple_menu = GetMenu(MENU_APPLE);
  if (apple_menu) {
    AddResMenu(apple_menu, 0x44525652L); /* 'DRVR' */
    InsertMenu(apple_menu);
  }
  file_menu = GetMenu(MENU_FILE);
  if (file_menu) InsertMenu(file_menu);
  DrawMenuBar();
}

static void handle_menu(long choice) {
  short menu_id = (short)((choice >> 16) & 0xFFFF);
  short item = (short)(choice & 0xFFFF);
  if (menu_id == 0) return;
  show_arrow();
  if (menu_id == MENU_APPLE) {
    if (item == 1) {
      NoteAlert(128);
    } else if (item > 2 && apple_menu) {
      unsigned char da_name[256];
      void *save_port = 0;
      GetPort(&save_port);
      GetItem(apple_menu, item, da_name);
      OpenDeskAcc(da_name);
      if (save_port) SetPort(save_port);
    }
  } else if (menu_id == MENU_FILE) {
    if (item == 1) world_generate(G);
    else if (item == 2) store_save();
    else if (item == 3) load_save(1);
    else if (item == 5) {
      ShowCursor();
      ExitToShell();
    }
  }
  HiliteMenu(0);
  if (game_win) SetPort(game_win);
  last_h = -9999;
  last_v = -9999;
}

static void poll_events(Input *in) {
  EventRecord ev;
  while (GetNextEvent(-1, &ev)) {
    if (ev.what == EVT_MOUSEDOWN) {
      void *which = 0;
      short part = FindWindow(ev.where_v, ev.where_h, &which);
      if (part == IN_MENUBAR) {
        show_arrow();
        handle_menu(MenuSelect(ev.where_v, ev.where_h));
      } else if (part == IN_SYSWINDOW) {
        show_arrow();
        SystemClick(&ev, which);
      } else if (part == IN_CONTENT) {
        if (which != FrontWindow()) {
          SelectWindow(which);
        } else if (G->craft_on) {
          SetPort(game_win);
          in->click_x = ev.where_h;
          in->click_y = ev.where_v;
          in->click = 1;
        } else if (!mouse_look_on && ev.where_v >= VIEW_TOP) {
          mouse_look_on = 1;
          center_mouse();
          last_h = CX;
          last_v = CY;
        }
      }
    } else if (ev.what == EVT_KEYDOWN || ev.what == EVT_AUTOKEY) {
      short ch = (short)(ev.message & 0xFF);
      if (ev.modifiers & CMD_KEY) {
        if (ev.what == EVT_KEYDOWN) handle_menu(MenuKey(ch));
      } else if (ev.what == EVT_KEYDOWN && (ch == '\t' || ch == 'm' || ch == 'M')) {
        /* Tab (or M) toggles mouse-look vs menu arrow cursor; Esc is reserved on FPGA. */
        mouse_look_on = !mouse_look_on;
        last_h = -9999;
        last_v = -9999;
      }
    } else if (ev.what == EVT_UPDATE) {
      void *w = (void *)ev.message;
      BeginUpdate(w);
      if (w == game_win && G && FrontWindow() == game_win) {
        SetPort(game_win);
        game_draw(G, fb, stride);
      }
      EndUpdate(w);
    }
  }
}

static void read_input(Input *in) {
  unsigned char keys[16];
  short v = CY, h = CX, down;
  static const short digits[8] = {0x12, 0x13, 0x14, 0x15, 0x17, 0x16, 0x1A, 0x1C};
  int i, active;
  memset(in, 0, sizeof *in);
  poll_events(in);
  active = (FrontWindow() == game_win);
  if (!active) {
    show_arrow();
    return;
  }
  SetPort(game_win);
  GetKeys(keys);
  down = Button();
  GetMouse(&v, &h);
  /* Moving the pointer near the top (v < 44) or opening Craft/Tab/M shows the
     standard Mac arrow cursor so the Apple and File menus work normally. */
  if (G->craft_on || !mouse_look_on || v < 44) {
    if (v < 44) mouse_look_on = 0;
    show_arrow();
    last_h = h;
    last_v = v;
  } else {
    int dx = 0, dy = 0;
    if (last_h > -1000 && !(h == CX && v == CY)) {
      dx = h - last_h;
      dy = v - last_v;
    }
    if (dx > 40) dx = 40;
    if (dx < -40) dx = -40;
    if (dy > 30) dy = 30;
    if (dy < -30) dy = -30;
    in->look_x = (short)dx;
    in->look_y = (short)dy;
    center_mouse();
    last_h = CX;
    last_v = CY;
    hide_arrow();
  }
  in->dig = (unsigned char)(down && !G->craft_on && mouse_look_on && v >= VIEW_TOP);
  if (keydown(keys, 0x7E) || keydown(keys, 0x0D)) in->move_z = 1;
  if (keydown(keys, 0x7D) || keydown(keys, 0x01)) in->move_z = -1;
  if (keydown(keys, 0x7C) || keydown(keys, 0x02)) in->move_x = 1;
  if (keydown(keys, 0x7B) || keydown(keys, 0x00)) in->move_x = -1;
  in->jump = (unsigned char)keydown(keys, 0x31);
  if (keydown(keys, 0x24) && !keydown(key_prev, 0x24)) in->place = 1;
  if (keydown(keys, 0x08) && !keydown(key_prev, 0x08)) in->craft = 1;
  for (i = 0; i < 8; i++)
    if (keydown(keys, digits[i]) && !keydown(key_prev, digits[i])) in->select = (unsigned char)(i + 1);
  memcpy(key_prev, keys, 16);
}

int main(void) {
  MacRect bounds;
  long last;
  int i;
  InitGraf(a5() - 4);
  InitFonts();
  FlushEvents(-1, 0);
  InitWindows();
  InitMenus();
  TEInit();
  InitDialogs();
  InitCursor();
  for (i = 0; i < 4; i++) MoreMasters();

  setup_menus();

  /* Plain full-area window right below the 20-pixel menu bar, matching
     classic 512x342 Macintosh full-screen games. */
  bounds.top = 20;
  bounds.left = 0;
  bounds.bottom = 342;
  bounds.right = 512;
  game_win = NewWindow(0, &bounds, wtitle, 1, 2, (void *)-1L, 0, 0);
  if (!game_win) { SysBeep(20); ExitToShell(); }
  SetPort(game_win);

  fb = *(unsigned char **)((unsigned char *)game_win + 2);
  stride = (short)(*(short *)((unsigned char *)game_win + 6) & 0x3FFF);
  if (!fb || stride < 32) { SysBeep(20); ExitToShell(); }

  G = (Game *)NewPtrClear((long)sizeof(Game));
  savebuf = (unsigned char *)NewPtrClear(SAVE_BYTES);
  if (!G || !savebuf) { SysBeep(20); ExitToShell(); }
  if (load_save(0)) {
    MoveTo(188, 152);
    DrawString((const unsigned char *)"\024Generating Quarry...");
    world_generate(G);
  }
  FlushEvents(-1, 0);
  center_mouse();
  last_h = CX;
  last_v = CY;
  last = TickCount();
  for (;;) {
    Input in;
    long now;
    int steps;
    SystemTask();
    read_input(&in);
    if (FrontWindow() == game_win) {
      frame_look(G, &in);
      now = TickCount();
      steps = (int)(now - last);
      if (steps < 0) steps = 0;
      if (steps > 6) steps = 6;
      for (i = 0; i < steps; i++) {
        Input step = in;
        if (i > 0) { step.place = 0; step.craft = 0; step.select = 0; step.click = 0; }
        game_tick(G, &step);
      }
      if (steps > 0) last = now;
      if (G->beep) { SysBeep(4); G->beep = 0; }
      game_draw(G, fb, stride);
    } else {
      last = TickCount();
    }
  }
}
