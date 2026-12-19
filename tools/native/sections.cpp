// Optional SceneDesk section scanner. Input faces are in world meters.
// Outputs: triangle indices, classification, length or area and a point on the
// intersection. Classification 1 = crossing, 2 = duplicate finish, 3 = opposing
// contact. The caller owns all memory. There is no persistent scene or file
// I/O.
#include <algorithm>
#include <array>
#include <cmath>
#include <numeric>
#include <vector>
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

namespace {
using namespace std;
using V = array<double, 3>;
using Face = array<V, 3>;
V add(V a, V b) {
  for (int j = 0; j < 3; j++)
    a[j] += b[j];
  return a;
}
V sub(V a, V b) {
  for (int j = 0; j < 3; j++)
    a[j] -= b[j];
  return a;
}
V mul(V a, double b) {
  for (double &x : a)
    x *= b;
  return a;
}
double dot(V a, V b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
V cross(V a, V b) {
  return {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
          a[0] * b[1] - a[1] * b[0]};
}
V unit(V v) { return mul(v, 1 / sqrt(dot(v, v))); }
struct Box {
  V lo{1e100, 1e100, 1e100}, hi{-1e100, -1e100, -1e100};
  void put(V p) {
    for (int j = 0; j < 3; j++) {
      lo[j] = min(lo[j], p[j]);
      hi[j] = max(hi[j], p[j]);
    }
  }
  bool hit(const Box &b) const {
    for (int j = 0; j < 3; j++)
      if (hi[j] + 1e-9 < b.lo[j] || b.hi[j] + 1e-9 < lo[j])
        return false;
    return true;
  }
};
struct Node {
  Box box;
  int first, stop, l = -1, r = -1;
};
struct Tree {
  vector<Node> nodes;
  vector<Box> bounds;
  vector<int> order;
  int split(int a, int b) {
    int id = (int)nodes.size();
    Box ext;
    for (int k = a; k < b; k++) {
      auto &bb = bounds[order[k]];
      ext.put(bb.lo);
      ext.put(bb.hi);
    }
    nodes.push_back(Node{ext, a, b});
    if (b - a <= 5)
      return id;
    V dim = sub(ext.hi, ext.lo);
    int ax = (int)(max_element(dim.begin(), dim.end()) - dim.begin()),
        mid = (a + b) / 2;
    nth_element(order.begin() + a, order.begin() + mid, order.begin() + b,
                [&](int i, int j) {
                  auto &x = bounds[i], &y = bounds[j];
                  return x.lo[ax] + x.hi[ax] < y.lo[ax] + y.hi[ax];
                });
    int l = split(a, mid), r = split(mid, b);
    nodes[id].l = l;
    nodes[id].r = r;
    return id;
  }
  void build() {
    order.resize(bounds.size());
    iota(order.begin(), order.end(), 0);
    nodes.clear();
    nodes.reserve(bounds.size());
    if (!order.empty())
      split(0, (int)order.size());
  }
  template <class F>
  void query(const Box &b, const F &callback, int id = 0) const {
    const auto &n = nodes[id];
    if (!n.box.hit(b))
      return;
    if (n.l < 0) {
      for (int j = n.first; j < n.stop; j++) {
        int k = order[j];
        if (bounds[k].hit(b))
          callback(k);
      }
    } else {
      query(b, callback, n.l);
      query(b, callback, n.r);
    }
  }
};
Box expanded(Box b, double delta) {
  for (int j = 0; j < 3; j++) {
    b.lo[j] -= delta;
    b.hi[j] += delta;
  }
  return b;
}
static double coincidentArea(const Face &a, const Face &b, double tol,
                             bool &aligned) {
  V na = cross(sub(a[1], a[0]), sub(a[2], a[0]));
  V nb = cross(sub(b[1], b[0]), sub(b[2], b[0]));
  double aa = dot(na, na), bb = dot(nb, nb);
  if (aa < 1e-23 || bb < 1e-23)
    return 0.;
  double ab = dot(na, nb);
  aligned = ab > 0;
  if (ab * ab < aa * bb * (1 - 1e-8))
    return 0.;
  na = mul(na, 1 / sqrt(aa));
  for (auto &p : b)
    if (abs(dot(sub(p, a[0]), na)) > tol)
      return 0.;
  V tmp[2][12];
  int n = 3, k = 0;
  for (int u = 0; u < 3; u++)
    tmp[0][u] = b[u];
  for (int u = 0; u < 3; u++) {
    V direction = cross(na, sub(a[(u + 1) % 3], a[u]));
    int len = 0;
    for (int j = 0; j < n; j++) {
      auto &p = tmp[k][j], &q = tmp[k][(j + 1) % n];
      double x = dot(sub(p, a[u]), direction), y = dot(sub(q, a[u]), direction);
      if (x >= 0)
        tmp[1 - k][len++] = p;
      if ((x >= 0) != (y >= 0))
        tmp[1 - k][len++] = add(p, mul(sub(q, p), x / (x - y)));
    }
    if (len < 3)
      return 0.;
    n = len;
    k = 1 - k;
  }
  V norm{};
  for (int j = 2; j < n; j++)
    norm = add(norm,
               cross(sub(tmp[k][j - 1], tmp[k][0]), sub(tmp[k][j], tmp[k][0])));
  return abs(dot(norm, na)) * .5;
}
namespace sections {
struct Cut {
  double lo = 1e99, hi = -1e99;
  V left{}, right{};
};
bool interval(const Face &a, V at, V n, V axis, double tol, Cut &out) {
  V ds{};
  for (int i = 0; i < 3; i++)
    ds[i] = dot(sub(a[i], at), n);
  if (*min_element(ds.begin(), ds.end()) >= -tol ||
      *max_element(ds.begin(), ds.end()) <= tol)
    return false;
  for (int i = 0; i < 3; i++) {
    int j = (i + 1) % 3;
    if ((ds[i] < 0) == (ds[j] < 0))
      continue;
    V p = add(a[i], mul(sub(a[j], a[i]), ds[i] / (ds[i] - ds[j])));
    double k = dot(p, axis);
    if (k < out.lo) {
      out.left = p;
      out.lo = k;
    }
    if (k > out.hi) {
      out.right = p;
      out.hi = k;
    }
  }
  return out.hi - out.lo > tol;
}
// A coplanar witness must lie inside the intersection polygon. The centroid
// of a large facade triangle can be several meters away from a small fixture.
V overlapPoint(const Face &a, const Face &b, V n) {
  V v[2][16];
  int k = 0, count = 3;
  copy(b.begin(), b.end(), v[0]);
  for (int i = 0; i < 3; i++) {
    auto inside = cross(n, sub(a[(i + 1) % 3], a[i]));
    int m = 0;
    for (int j = 0; j < count; j++) {
      const auto &p = v[k][j];
      const auto &q = v[k][(j + 1) % count];
      double s = dot(sub(p, a[i]), inside), t = dot(sub(q, a[i]), inside);
      if (s >= 0)
        v[1 - k][m++] = p;
      if ((s >= 0) != (t >= 0))
        v[1 - k][m++] = add(p, mul(sub(q, p), s / (s - t)));
    }
    k = 1 - k;
    count = m;
  }
  V sum{};
  for (int j = 0; j < count; j++)
    sum = add(sum, v[k][j]);
  return count ? mul(sum, 1. / count) : b[0];
}
int classify(const Face &a, const Face &b, double tol, double areaTol,
             double &weight, V &point) {
  V u = cross(sub(a[1], a[0]), sub(a[2], a[0])),
    v = cross(sub(b[1], b[0]), sub(b[2], b[0]));
  if (dot(u, u) < 1e-23 || dot(v, v) < 1e-23)
    return 0;
  u = unit(u);
  v = unit(v);
  V axis = cross(u, v);
  if (dot(axis, axis) < 1e-8) {
    bool aligned = false;
    weight = coincidentArea(a, b, tol, aligned);
    if (weight < areaTol)
      return 0;
    point = overlapPoint(a, b, u);
    return aligned ? 2 : 3;
  }
  axis = unit(axis);
  Cut c, d;
  if (!interval(a, b[0], v, axis, tol, c) ||
      !interval(b, a[0], u, axis, tol, d))
    return 0;
  const double lo = max(c.lo, d.lo), hi = min(c.hi, d.hi);
  weight = hi - lo;
  if (weight <= tol)
    return 0;
  point = add(c.left, mul(axis, (hi + lo) * .5 - c.lo));
  return 1;
}
} // namespace sections
} // namespace
using namespace std;
API long long section_scan(int rows, const double *data, int groups,
                           const int *ids, int mode, double tol, double areaTol,
                           int capacity, double *records) {
  if (rows < 1 || rows > 2000000 || !data || groups != rows || !ids ||
      capacity < 0 || !records || !isfinite(tol) || !isfinite(areaTol) ||
      tol < 0 || tol > .01 || areaTol <= 0)
    return -1;
  try {
    vector<Face> faces(rows);
    Tree tree;
    tree.bounds.resize(rows);
    for (int i = 0; i < rows; i++)
      for (int j = 0; j < 3; j++) {
        V &p = faces[i][j];
        for (int k = 0; k < 3; k++)
          p[k] = data[i * 9 + j * 3 + k];
        tree.bounds[i].put(p);
      }
    tree.build();
    long long n = 0;
    for (int i = 0; i < rows; i++)
      tree.query(expanded(tree.bounds[i], tol), [&](int j) {
        if (i >= j || ((mode & 1) && ids[i] == ids[j]) ||
            ((mode & 2) && ids[i] != ids[j]))
          return;
        V p{};
        double w = 0;
        int kind = sections::classify(faces[i], faces[j], tol, areaTol, w, p);
        if (!kind || (kind == 3 && !(mode & 4)))
          return;
        if (n < capacity) {
          double *q = records + n * 7;
          q[0] = i;
          q[1] = j;
          q[2] = kind;
          q[3] = w;
          for (int k = 0; k < 3; k++)
            q[k + 4] = p[k];
        }
        ++n;
      });
    return n;
  } catch (...) {
    return -2;
  }
}
