#include "game.h"

/* 1-bit patterns, bit 7 is the leftmost pixel. Same shapes as the ROM grays. */
static const unsigned char PAT[16][8] = {
  {0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00},
  {0x88,0x22,0x88,0x22,0x88,0x22,0x88,0x22},
  {0xAA,0x55,0xAA,0x55,0xAA,0x55,0xAA,0x55},
  {0x77,0xDD,0x77,0xDD,0x77,0xDD,0x77,0xDD},
  {0xFF,0xFF,0xFF,0xFF,0xFF,0xFF,0xFF,0xFF},
  {0xFF,0x00,0x00,0x00,0xFF,0x00,0x00,0x00},
  {0x88,0x88,0x88,0x88,0x88,0x88,0x88,0x88},
  {0xFF,0x88,0x88,0x88,0xFF,0x22,0x22,0x22},
  {0x44,0xAA,0x11,0xAA,0x44,0xAA,0x11,0xAA},
  {0x00,0x00,0xFF,0x00,0x00,0x00,0xFF,0x00},
  {0x08,0x00,0x80,0x00,0x08,0x00,0x80,0x00},
  {0xFF,0xFF,0xF7,0xFF,0xFF,0x7F,0xFF,0xFF},
  {0xCC,0xCC,0x33,0x33,0xCC,0xCC,0x33,0x33},
  {0x80,0x00,0x00,0x00,0x08,0x00,0x00,0x00},
  {0x3C,0x42,0x81,0x81,0x81,0x81,0x42,0x3C},
  {0x00,0x00,0xFF,0x77,0xDD,0x77,0xDD,0x77}
};

static const unsigned char GLY[12][5] = {
  {7,5,5,5,7},{2,6,2,2,7},{7,1,7,4,7},{7,1,7,1,7},{5,5,7,1,1},
  {7,4,7,1,7},{7,4,7,5,7},{7,1,1,1,1},{7,5,7,5,7},{7,5,7,1,1},
  {7,5,7,4,4}, /* 10 P */
  {7,5,7,5,5}  /* 11 M */
};

static int pat_for(int id, int face) {
  int top = face == 2;
  switch (id) {
    case GRASS: return top ? 1 : 15;
    case DIRT: return 3;
    case STONE: return 2;
    case LOG: return top ? 14 : 6;
    case LEAVES: return 8;
    case PLANKS: return 5;
    case COBBLE: return 7;
    case SAND: return 10;
    case WATER: return 9;
    case COAL: return 11;
    case BEDROCK: return 4;
    default: return 2;
  }
}

static void dot(unsigned char *row, int x, int black) {
  unsigned char m, *p;
  if ((unsigned)x >= 512) return;
  m = (unsigned char)(0x80 >> (x & 7));
  p = row + (x >> 3);
  if (black) *p = (unsigned char)(*p | m);
  else *p = (unsigned char)(*p & (unsigned char)~m);
}

static void hspan(unsigned char *fb, int stride, int y, int x0, int x1, int pat, int dark) {
  unsigned char bits, *row;
  int x;
  if ((unsigned)y >= 342) return;
  if (x0 < 0) x0 = 0;
  if (x1 > 511) x1 = 511;
  if (x0 > x1) return;
  bits = PAT[pat & 15][y & 7];
  if (dark) bits = (unsigned char)(bits | 0x55);
  row = fb + y * stride;
  x = x0;
  while (x <= x1 && (x & 7)) {
    dot(row, x, (bits >> (7 - (x & 7))) & 1);
    x++;
  }
  while (x + 7 <= x1) {
    row[x >> 3] = bits;
    x += 8;
  }
  while (x <= x1) {
    dot(row, x, (bits >> (7 - (x & 7))) & 1);
    x++;
  }
}

static void fill_rows(unsigned char *fb, int stride, int y0, int y1, int sky) {
  int y, x;
  if (y0 < 0) y0 = 0;
  if (y1 > 341) y1 = 341;
  for (y = y0; y <= y1; y++) {
    unsigned char b = sky == 2 ? 0xFF : sky == 1 ? ((y & 1) ? 0x55 : 0xAA) : 0;
    unsigned char *row = fb + y * stride;
    for (x = 0; x < stride && x < 64; x++) row[x] = b;
  }
}

/* View space. z is depth. A negative z is behind the eye.
   16-bit products use the 68000 hardware MULS.W instruction directly. */
static void eye_view(int dx, int dy, int dz, short s, short c, short sp, short cp,
                    int *ox, int *oy, int *oz) {
  short sdx = (short)dx, sdy = (short)dy, sdz = (short)dz;
  short rx = (short)(((long)sdx * c - (long)sdz * s) >> 8);
  short rz = (short)(((long)sdx * s + (long)sdz * c) >> 8);
  *ox = rx;
  /* Positive pitch looks up: points ahead (+rz) shift down in view Y (-oy). */
  *oy = (int)(((long)sdy * cp - (long)rz * sp) >> 8);
  *oz = (int)(((long)rz * cp + (long)sdy * sp) >> 8);
}

static void to_screen(int rx, int y2, int z2, int *sx, int *sy) {
  /* Keep exact perspective coordinates inside short range so off-screen
     corners do not bend polygon edges before scanline clipping. */
  long px = CX + ((long)rx * 240) / z2;
  long py = CY - ((long)y2 * 240) / z2;
  if (px < -16000) px = -16000;
  if (px > 16000) px = 16000;
  if (py < -16000) py = -16000;
  if (py > 16000) py = 16000;
  *sx = (int)px;
  *sy = (int)py;
}

/* Keep the part of the quad with z >= 48. Dropping a whole face when one
   corner is behind the eye leaves the ground and the near walls as a white
   void. Cutting the edge at z=48 keeps the visible part. */
__attribute__((noinline))
static int clip_near(const int *ix, const int *iy, const int *iz, int *ox, int *oy, int *oz) {
  int i, m = 0;
  for (i = 0; i < 4; i++) {
    int i1 = (i + 1) & 3;
    int az = iz[i], bz = iz[i1];
    int ain = az >= 48, bin = bz >= 48;
    if (m >= 6) return m;
    if (ain && bin) {
      ox[m] = ix[i1]; oy[m] = iy[i1]; oz[m] = iz[i1]; m++;
    } else if (ain || bin) {
      long dz = (long)bz - az;
      int cx, cy;
      if (dz == 0) continue;
      cx = (int)(ix[i] + (long)(ix[i1] - ix[i]) * (48 - az) / dz);
      cy = (int)(iy[i] + (long)(iy[i1] - iy[i]) * (48 - az) / dz);
      ox[m] = cx; oy[m] = cy; oz[m] = 48; m++;
      if (bin && m < 8) { ox[m] = ix[i1]; oy[m] = iy[i1]; oz[m] = iz[i1]; m++; }
    }
  }
  return m;
}

/* Screen corners of one world quad. Returns how many (0, or 3 to 5).
   Faces completely behind the near plane or completely outside the viewport
   are rejected immediately so they never evict visible geometry. */
static int project_face(const Game *g, short s, short c, short sp, short cp,
                        const int *wx, const int *wy, const int *wz,
                        int *sx, int *sy) {
  int ex = g->px, ey = g->py + 384, ez = g->pz;
  int vx[4], vy[4], vz[4], cx[8], cy[8], cz[8];
  int n, i, in_front = 0, behind = 0;
  int minx = 30000, maxx = -30000, miny = 30000, maxy = -30000;
  for (i = 0; i < 4; i++) {
    eye_view(wx[i] - ex, wy[i] - ey, wz[i] - ez, s, c, sp, cp, &vx[i], &vy[i], &vz[i]);
    if (vz[i] >= 48) in_front = 1;
    else behind = 1;
  }
  if (!in_front) return 0;
  if (!behind) {
    n = 4;
    for (i = 0; i < 4; i++) to_screen(vx[i], vy[i], vz[i], &sx[i], &sy[i]);
  } else {
    n = clip_near(vx, vy, vz, cx, cy, cz);
    if (n < 3 || n > 5) return 0;
    for (i = 0; i < n; i++) to_screen(cx[i], cy[i], cz[i], &sx[i], &sy[i]);
  }
  for (i = 0; i < n; i++) {
    if (sx[i] < minx) minx = sx[i];
    if (sx[i] > maxx) maxx = sx[i];
    if (sy[i] < miny) miny = sy[i];
    if (sy[i] > maxy) maxy = sy[i];
  }
  if (maxx < 0 || minx > 511 || maxy < VIEW_TOP || miny > VIEW_BOT) return 0;
  return n;
}

static void add_face(Game *g, const int *xs, const int *ys, int n, int dist, int pat) {
  int i, slot, far = -1, far_i = 0;
  Face *f;
  if (n < 3) return;
  if (dist > 30000) dist = 30000;
  if (g->nfaces < MAX_FACES) slot = g->nfaces++;
  else {
    for (i = 0; i < MAX_FACES; i++)
      if (g->faces[i].dist > far) { far = g->faces[i].dist; far_i = i; }
    if (dist >= far) return;
    slot = far_i;
  }
  f = &g->faces[slot];
  f->n = (unsigned char)n;
  for (i = 0; i < n; i++) { f->x[i] = (short)xs[i]; f->y[i] = (short)ys[i]; }
  f->dist = (short)dist;
  f->pat = (unsigned char)pat;
}

static void corners(int bx, int by, int bz, int face, int *x, int *y, int *z) {
  int x0 = bx << 8, x1 = (bx + 1) << 8;
  int y0 = by << 8, y1 = (by + 1) << 8;
  int z0 = bz << 8, z1 = (bz + 1) << 8;
  if (face == 0) {
    x[0] = x[1] = x[2] = x[3] = x1;
    y[0] = y[1] = y0; y[2] = y[3] = y1;
    z[0] = z[3] = z0; z[1] = z[2] = z1;
  } else if (face == 1) {
    x[0] = x[1] = x[2] = x[3] = x0;
    y[0] = y[1] = y0; y[2] = y[3] = y1;
    z[0] = z[3] = z1; z[1] = z[2] = z0;
  } else if (face == 2) {
    y[0] = y[1] = y[2] = y[3] = y1;
    x[0] = x[3] = x0; x[1] = x[2] = x1;
    z[0] = z[1] = z0; z[2] = z[3] = z1;
  } else if (face == 3) {
    y[0] = y[1] = y[2] = y[3] = y0;
    x[0] = x[3] = x0; x[1] = x[2] = x1;
    z[0] = z[1] = z1; z[2] = z[3] = z0;
  } else if (face == 4) {
    z[0] = z[1] = z[2] = z[3] = z1;
    x[0] = x[3] = x0; x[1] = x[2] = x1;
    y[0] = y[1] = y0; y[2] = y[3] = y1;
  } else {
    z[0] = z[1] = z[2] = z[3] = z0;
    x[0] = x[3] = x1; x[1] = x[2] = x0;
    y[0] = y[1] = y0; y[2] = y[3] = y1;
  }
}

__attribute__((noinline))
static void build_faces(Game *g) {
  static const signed char nx[6] = {1, -1, 0, 0, 0, 0};
  static const signed char ny[6] = {0, 0, 1, -1, 0, 0};
  static const signed char nz[6] = {0, 0, 0, 0, 1, -1};
  int ex = g->px, ey = g->py + 384, ez = g->pz;
  int cx = ex >> 8, cy = ey >> 8, cz = ez >> 8;
  short s = (short)isin(g->yaw), c = (short)icos(g->yaw);
  short sp = (short)isin(g->pitch), cp = (short)icos(g->pitch);
  int bx, by, bz, face;
  g->nfaces = 0;
  for (by = cy - 6; by <= cy + 6; by++)
    for (bz = cz - 6; bz <= cz + 6; bz++)
      for (bx = cx - 6; bx <= cx + 6; bx++) {
        int id, dx, dy, dz;
        if ((unsigned)bx >= WX || (unsigned)by >= WY || (unsigned)bz >= WZ) continue;
        id = cell(g, bx, by, bz);
        if (id == AIR) continue;
        dx = bx - cx; if (dx < 0) dx = -dx;
        dy = by - cy; if (dy < 0) dy = -dy;
        dz = bz - cz; if (dz < 0) dz = -dz;
        if (dx > 6 || dy > 6 || dz > 6) continue;
        for (face = 0; face < 6; face++) {
          int wx[4], wy[4], wz[4], sx[5], sy[5], i, dist, pat;
          int fcx, fcy, fcz;
          short qx, qy, qz;
          if (cell(g, bx + nx[face], by + ny[face], bz + nz[face]) != AIR) continue;
          /* Exact 8.8 eye backface check against the face plane. */
          if (face == 0 && ex <= ((bx + 1) << 8)) continue;
          if (face == 1 && ex >= (bx << 8)) continue;
          if (face == 2 && ey <= ((by + 1) << 8)) continue;
          if (face == 3 && ey >= (by << 8)) continue;
          if (face == 4 && ez <= ((bz + 1) << 8)) continue;
          if (face == 5 && ez >= (bz << 8)) continue;
          corners(bx, by, bz, face, wx, wy, wz);
          i = project_face(g, s, c, sp, cp, wx, wy, wz, sx, sy);
          if (i < 3) continue;
          /* Distance from eye cell center to block center guarantees one
             consistent back-to-front block order before visible faces of
             that block are painted. */
          fcx = (bx << 8) + 128 - ex;
          fcy = (by << 8) + 128 - ey;
          fcz = (bz << 8) + 128 - ez;
          qx = (short)(fcx >> 4); qy = (short)(fcy >> 4); qz = (short)(fcz >> 4);
          dist = (int)((long)qx * qx + (long)qy * qy + (long)qz * qz);
          pat = pat_for(id, face);
          if (g->break_ticks && bx == g->brk_x && by == g->brk_y && bz == g->brk_z && (g->time & 4))
            pat = 4;
          else if (g->aim_hit && bx == g->aim_x && by == g->aim_y && bz == g->aim_z)
            pat = 13;
          add_face(g, sx, sy, i, dist, pat);
        }
      }
  if (g->mob_hp) {
    int hx = (c * 100) >> 8;
    int hz = ((-s) * 100) >> 8;
    int wx[4], wy[4], wz[4], sx[5], sy[5], i, dist;
    short qx, qy, qz;
    int y0 = g->mob_y, y1 = g->mob_y + 400;
    wx[0] = g->mob_x - hx; wz[0] = g->mob_z - hz; wy[0] = y0;
    wx[1] = g->mob_x + hx; wz[1] = g->mob_z + hz; wy[1] = y0;
    wx[2] = g->mob_x + hx; wz[2] = g->mob_z + hz; wy[2] = y1;
    wx[3] = g->mob_x - hx; wz[3] = g->mob_z - hz; wy[3] = y1;
    i = project_face(g, s, c, sp, cp, wx, wy, wz, sx, sy);
    if (i >= 3) {
      qx = (short)((g->mob_x - ex) >> 4);
      qy = (short)((g->mob_y + 200 - ey) >> 4);
      qz = (short)((g->mob_z - ez) >> 4);
      dist = (int)((long)qx * qx + (long)qy * qy + (long)qz * qz);
      add_face(g, sx, sy, i, dist, 12);
    }
  }
}

/* Clip and draw a 1-pixel solid black edge inside [0..511] x [VIEW_TOP..VIEW_BOT]
   so horizontal and shallow cube borders stay crisp instead of dotted. */
static int outcode(int x, int y) {
  int c = 0;
  if (x < 0) c |= 1; else if (x > 511) c |= 2;
  if (y < VIEW_TOP) c |= 4; else if (y > VIEW_BOT) c |= 8;
  return c;
}

static void draw_edge(unsigned char *fb, int stride, int x0, int y0, int x1, int y1) {
  int c0 = outcode(x0, y0), c1 = outcode(x1, y1);
  int dx, dy, sx, sy, err;
  for (;;) {
    int c, x = 0, y = 0;
    if (!(c0 | c1)) break;
    if (c0 & c1) return;
    c = c0 ? c0 : c1;
    if (c & 8) { x = x0 + (int)((long)(x1 - x0) * (VIEW_BOT - y0) / (y1 - y0)); y = VIEW_BOT; }
    else if (c & 4) { x = x0 + (int)((long)(x1 - x0) * (VIEW_TOP - y0) / (y1 - y0)); y = VIEW_TOP; }
    else if (c & 2) { y = y0 + (int)((long)(y1 - y0) * (511 - x0) / (x1 - x0)); x = 511; }
    else { y = y0 + (int)((long)(y1 - y0) * (0 - x0) / (x1 - x0)); x = 0; }
    if (c == c0) { x0 = x; y0 = y; c0 = outcode(x0, y0); }
    else { x1 = x; y1 = y; c1 = outcode(x1, y1); }
  }
  dx = x1 - x0; sx = dx >= 0 ? 1 : -1; if (dx < 0) dx = -dx;
  dy = y1 - y0; sy = dy >= 0 ? 1 : -1; if (dy < 0) dy = -dy;
  err = (dx > dy ? dx : -dy) / 2;
  for (;;) {
    dot(fb + y0 * stride, x0, 1);
    if (x0 == x1 && y0 == y1) break;
    {
      int e2 = err;
      if (e2 > -dx) { err -= dy; x0 += sx; }
      if (e2 < dy) { err += dx; y0 += sy; }
    }
  }
}

static void paint_face(Game *g, unsigned char *fb, int stride, const Face *f) {
  int i, n, y, ymin = 9999, ymax = -9999;
  n = f->n;
  if (n < 3 || n > 5) return;
  for (i = 0; i < n; i++) {
    if (f->y[i] < ymin) ymin = f->y[i];
    if (f->y[i] > ymax) ymax = f->y[i];
  }
  if (ymin < VIEW_TOP) ymin = VIEW_TOP;
  if (ymax > VIEW_BOT) ymax = VIEW_BOT;
  if (ymin > ymax) return;
  for (y = ymin; y <= ymax; y++) { g->span_l[y] = 9999; g->span_r[y] = -9999; }
  for (i = 0; i < n; i++) {
    int i1 = i + 1; if (i1 == n) i1 = 0;
    int x0 = f->x[i], y0 = f->y[i];
    int x1 = f->x[i1], y1 = f->y[i1];
    int dy, x, step, yy, yend;
    if (y0 == y1) continue;
    if (y0 > y1) { int t = y0; y0 = y1; y1 = t; t = x0; x0 = x1; x1 = t; }
    dy = y1 - y0;
    x = x0 * 256;
    step = ((x1 - x0) * 256) / dy;
    yy = y0;
    if (yy < ymin) { x += step * (ymin - yy); yy = ymin; }
    yend = y1 > ymax ? ymax : y1;
    for (; yy <= yend; yy++) {
      int xi = x >> 8;
      if (xi < g->span_l[yy]) g->span_l[yy] = (short)xi;
      if (xi > g->span_r[yy]) g->span_r[yy] = (short)xi;
      x += step;
    }
  }
  for (y = ymin; y <= ymax; y++)
    if (g->span_l[y] <= g->span_r[y])
      hspan(fb, stride, y, g->span_l[y], g->span_r[y], f->pat, g->dark);
  for (i = 0; i < n; i++) {
    int i1 = i + 1; if (i1 == n) i1 = 0;
    draw_edge(fb, stride, f->x[i], f->y[i], f->x[i1], f->y[i1]);
  }
}

static void glyph(unsigned char *fb, int stride, int x, int y, int ch) {
  int row, col;
  if (ch < 0 || ch > 11) return;
  for (row = 0; row < 5; row++) {
    unsigned char bits = GLY[ch][row];
    unsigned char *line = fb + (y + row) * stride;
    for (col = 0; col < 3; col++)
      if (bits & (4 >> col)) dot(line, x + col, 1);
  }
}

static void frame(unsigned char *fb, int stride, int x, int y, int w, int h) {
  int i;
  unsigned char *top = fb + y * stride, *bot = fb + (y + h - 1) * stride;
  for (i = 0; i < w; i++) { dot(top, x + i, 1); dot(bot, x + i, 1); }
  for (i = 0; i < h; i++) {
    unsigned char *row = fb + (y + i) * stride;
    dot(row, x, 1); dot(row, x + w - 1, 1);
  }
}

static void icon(unsigned char *fb, int stride, int x, int y, int pat) {
  int row, col;
  for (row = 0; row < 16; row++) {
    unsigned char bits = PAT[pat & 15][row & 7];
    unsigned char *line = fb + (y + row) * stride;
    for (col = 0; col < 16; col++)
      dot(line, x + col, (bits >> (7 - (col & 7))) & 1);
  }
}

static void invert_box(unsigned char *fb, int stride, int x, int y, int w, int h) {
  int row, col;
  for (row = 0; row < h; row++) {
    unsigned char *line = fb + (y + row) * stride;
    for (col = 0; col < w; col++) {
      unsigned char m = (unsigned char)(0x80 >> ((x + col) & 7));
      unsigned char *p = line + ((x + col) >> 3);
      *p = (unsigned char)(*p ^ m);
    }
  }
}

static void hotbar(Game *g, unsigned char *fb, int stride) {
  int s;
  for (s = 0; s < 8; s++) {
    int x = SLOT0_X + s * SLOT_PITCH;
    int id = g->hot_n[s] ? g->hot_id[s] : 0;
    frame(fb, stride, x, SLOT_Y, SLOT_SIZE, SLOT_SIZE);
    if (id >= GRASS && id <= BEDROCK)
      icon(fb, stride, x + 6, SLOT_Y + 4, pat_for(id, 2));
    else if (id == MALLET) glyph(fb, stride, x + 12, SLOT_Y + 10, 11);
    else if (id == PICK) glyph(fb, stride, x + 12, SLOT_Y + 10, 10);
    else if (id == STICKS) icon(fb, stride, x + 6, SLOT_Y + 4, 6);
    if (g->hot_n[s] > 1) {
      int n = g->hot_n[s];
      if (n > 99) n = 99;
      if (n >= 10) glyph(fb, stride, x + 16, SLOT_Y + 20, n / 10);
      glyph(fb, stride, x + 20, SLOT_Y + 20, n % 10);
    }
    if (s == g->slot) invert_box(fb, stride, x + 1, SLOT_Y + 1, SLOT_SIZE - 2, SLOT_SIZE - 2);
  }
}

static void craft_panel(const Game *g, unsigned char *fb, int stride) {
  int i, id = 0, n = 0, ok, y, x;
  for (y = PANEL_Y; y < PANEL_Y + PANEL_H; y++) {
    unsigned char *row = fb + y * stride;
    for (x = PANEL_X; x < PANEL_X + PANEL_W; x++) dot(row, x, 0);
  }
  frame(fb, stride, PANEL_X, PANEL_Y, PANEL_W, PANEL_H);
  frame(fb, stride, PANEL_X + 2, PANEL_Y + 2, PANEL_W - 4, PANEL_H - 4);
  for (i = 0; i < 4; i++) {
    int x = GRID_X + (i & 1) * GRID_P;
    int y = GRID_Y + (i >> 1) * GRID_P;
    frame(fb, stride, x, y, GRID_S, GRID_S);
    if (g->craft[i] >= GRASS && g->craft[i] <= BEDROCK)
      icon(fb, stride, x + 8, y + 8, pat_for(g->craft[i], 2));
    else if (g->craft[i] == STICKS) icon(fb, stride, x + 8, y + 8, 6);
    else if (g->craft[i] == MALLET) glyph(fb, stride, x + 14, y + 12, 11);
    else if (g->craft[i] == PICK) glyph(fb, stride, x + 14, y + 12, 10);
  }
  frame(fb, stride, OUT_X, OUT_Y, GRID_S, GRID_S);
  ok = craft_preview(g, &id, &n);
  if (ok) {
    if (id >= GRASS && id <= BEDROCK) icon(fb, stride, OUT_X + 8, OUT_Y + 8, pat_for(id, 2));
    else if (id == STICKS) icon(fb, stride, OUT_X + 8, OUT_Y + 8, 6);
    else if (id == MALLET) glyph(fb, stride, OUT_X + 14, OUT_Y + 12, 11);
    else if (id == PICK) glyph(fb, stride, OUT_X + 14, OUT_Y + 12, 10);
    if (n > 1) glyph(fb, stride, OUT_X + 20, OUT_Y + 22, n % 10);
  }
}

void game_draw(Game *g, unsigned char *fb, int stride) {
  int order[MAX_FACES];
  int i, n, phase, sunx;
  fill_rows(fb, stride, VIEW_TOP, VIEW_BOT, g->sky);
  fill_rows(fb, stride, 300, 341, 0);
  /* Hotbar sits below the view. Draw it before the slow face build so it
     stays up while the world is being painted. */
  hotbar(g, fb, stride);
  phase = g->time % 3600;
  sunx = 36 + (phase * 430) / 3600;
  for (i = 0; i < 16; i++) {
    int y = 42 + (i < 8 ? i : 16 - i) / 2;
    int x;
    unsigned char *row;
    if (y < VIEW_TOP || y > VIEW_BOT) continue;
    row = fb + y * stride;
    for (x = 0; x < 16; x++) dot(row, sunx + x, g->sky != 2);
  }
  build_faces(g);
  n = g->nfaces;
  for (i = 0; i < n; i++) order[i] = i;
  for (i = 1; i < n; i++) {
    int k = order[i], d = g->faces[k].dist, j = i;
    while (j > 0 && g->faces[order[j - 1]].dist < d) { order[j] = order[j - 1]; j--; }
    order[j] = k;
  }
  for (i = 0; i < n; i++) paint_face(g, fb, stride, &g->faces[order[i]]);
  if (!g->craft_on) {
    int c;
    for (c = -4; c <= 4; c++) if (c < -1 || c > 1) {
      unsigned char *row = fb + CY * stride;
      dot(row, CX + c, 1);
      dot(fb + (CY + c) * stride, CX, 1);
    }
  }
  for (i = 0; i < 10; i++) {
    int x = 8 + i * 10;
    frame(fb, stride, x, 24, 8, 8);
    if (i < g->hp) {
      int r, c;
      for (r = 1; r < 7; r++) {
        unsigned char *row = fb + (24 + r) * stride;
        for (c = 1; c < 7; c++) dot(row, x + c, 1);
      }
    }
  }
  if (g->craft_on) craft_panel(g, fb, stride);
}
