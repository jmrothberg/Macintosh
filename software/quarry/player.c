#include "game.h"

static int overlaps(const Game *g, int px, int py, int pz) {
  int x0 = (px - 90) >> 8, x1 = (px + 89) >> 8;
  int z0 = (pz - 90) >> 8, z1 = (pz + 89) >> 8;
  int y0 = py >> 8, y1 = (py + 419) >> 8;
  int x, y, z;
  if (y0 < 0) y0 = 0;
  for (y = y0; y <= y1; y++)
    for (x = x0; x <= x1; x++)
      for (z = z0; z <= z1; z++)
        if (cell(g, x, y, z) != AIR) return 1;
  return 0;
}

static void slide(Game *g, int dx, int dz) {
  if (!overlaps(g, g->px + dx, g->py, g->pz)) g->px = (short)(g->px + dx);
  else if (g->on_ground && !overlaps(g, g->px + dx, g->py + 256, g->pz)) {
    g->px = (short)(g->px + dx);
    g->py = (short)(g->py + 256);
  }
  if (!overlaps(g, g->px, g->py, g->pz + dz)) g->pz = (short)(g->pz + dz);
  else if (g->on_ground && !overlaps(g, g->px, g->py + 256, g->pz + dz)) {
    g->pz = (short)(g->pz + dz);
    g->py = (short)(g->py + 256);
  }
}

void frame_look(Game *g, const Input *in) {
  if (g->craft_on) return;
  g->yaw = (short)((g->yaw + in->look_x / 2) & 255);
  /* Moving the mouse up gives negative look_y and tilts the gaze up (+pitch). */
  g->pitch = (short)(g->pitch - in->look_y / 2);
  if (g->pitch > 24) g->pitch = 24;
  if (g->pitch < -24) g->pitch = -24;
}

void player_move(Game *g, const Input *in) {
  int s = isin(g->yaw), c = icos(g->yaw);
  int spd = 18;
  int dx = 0, dz = 0;
  int ny;
  if (in->move_z) {
    dx += (s * in->move_z * spd) >> 8;
    dz += (c * in->move_z * spd) >> 8;
  }
  if (in->move_x) {
    dx += (c * in->move_x * spd) >> 8;
    dz += ((-s) * in->move_x * spd) >> 8;
  }
  slide(g, dx, dz);
  if (in->jump && g->on_ground) {
    g->vy = 78;
    g->on_ground = 0;
  }
  g->vy = (short)(g->vy - 10);
  if (g->vy < -160) g->vy = -160;
  ny = g->py + g->vy;
  if (ny < 0) ny = 0;
  if (!overlaps(g, g->px, ny, g->pz)) {
    g->py = (short)ny;
    if (g->vy) g->on_ground = 0;
  } else if (g->vy < 0) {
    /* Land on the solid instead of stopping a whole step above it. */
    int lo = ny, hi = g->py;
    while (hi - lo > 1) {
      int mid = (lo + hi) >> 1;
      if (overlaps(g, g->px, mid, g->pz)) lo = mid;
      else hi = mid;
    }
    if (!overlaps(g, g->px, hi, g->pz)) g->py = (short)hi;
    g->on_ground = 1;
    g->vy = 0;
  } else {
    g->vy = 0;
  }
}
