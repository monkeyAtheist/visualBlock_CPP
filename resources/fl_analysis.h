// fl_analysis.h — calcul sur des mesures, pour les blocs de la famille « Analyse » (0.26) : dérivées et
// intégrales d'une série, champs sur une grille, statistiques, interpolation et ajustement.
//
// Une série est un tableau de flottants, pris à pas constant (« pas ») ou avec ses abscisses. Un champ est
// un tableau à deux dimensions échantillonné sur une grille régulière : la rangée i est à l'ordonnée
// y = i · dy, la colonne j à l'abscisse x = j · dx, comme les pixels d'une image.
//
// Des tailles qui ne s'accordent pas (deux séries de longueurs différentes, un champ aux rangées inégales)
// lèvent une erreur de code −5, comme en algèbre ; une valeur hors de son domaine (un pas nul, des
// abscisses qui ne croissent pas, un nombre de classes nul) une erreur de code −4 ; un calcul qui n'a pas
// de sens (une droite par des points de même abscisse) une erreur de code −6.
//
// Les résultats suivent ceux de numpy et de scipy : numpy.gradient, scipy.integrate.trapezoid, simpson et
// cumulative_trapezoid, numpy.percentile, numpy.histogram, scipy.interpolate.CubicSpline (spline
// naturelle), numpy.polyfit.
//
// En-tête seul, C++17, sans dépendance externe. Copié tel quel dans build/gen.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

#include "fl_algebra.h"
#include "fl_runtime.h"

namespace flrt {

namespace analysis {

inline double size_of(std::size_t n)
{
    return static_cast<double>(n);
}

inline void same_length(const Vector& x, const Vector& y, const char* what, const std::string& where)
{
    if (x.size() != y.size()) {
        throw Error(kDimension,
                    std::string(what) + " : les deux séries n'ont pas la même taille (" + algebra::count_text(x.size()) + " et " +
                        algebra::count_text(y.size()) + ")",
                    where);
    }
}

// Un pas de dérivation : ni nul, ni infini, ni « pas un nombre ».
inline void step_ok(double h, const char* what, const char* name, const std::string& where)
{
    if (!std::isfinite(h) || h == 0)
        throw Error(kBadValue, std::string(what) + " : le " + name + " doit être un nombre non nul (" + to_string(h) + " reçu)", where);
}

// Des abscisses qui croissent strictement : ce qu'il faut pour interpoler.
inline void increasing(const Vector& x, const char* what, const std::string& where)
{
    for (std::size_t k = 1; k < x.size(); ++k) {
        if (!(x[k] > x[k - 1]))
            throw Error(kBadValue,
                        std::string(what) + " : les abscisses doivent croître strictement (" + to_string(x[k - 1]) + " puis " +
                            to_string(x[k]) + ", aux indices " + std::to_string(k - 1) + " et " + std::to_string(k) + ")",
                        where);
    }
}

// Des abscisses qui croissent ou décroissent strictement : ce qu'il faut pour dériver.
inline void monotonic(const Vector& x, const char* what, const std::string& where)
{
    if (x.size() < 2) return;
    const bool up = x[1] > x[0];
    for (std::size_t k = 1; k < x.size(); ++k) {
        if (!(up ? x[k] > x[k - 1] : x[k] < x[k - 1]))
            throw Error(kBadValue,
                        std::string(what) + " : les abscisses doivent croître, ou décroître, strictement (" + to_string(x[k - 1]) + " puis " +
                            to_string(x[k]) + ", aux indices " + std::to_string(k - 1) + " et " + std::to_string(k) + ")",
                        where);
    }
}

// Les colonnes d'un champ : toutes ses rangées doivent avoir la même longueur.
inline std::size_t columns(const Rows& f, const char* what, const std::string& where)
{
    const std::size_t c = f.empty() ? 0 : f[0].size();
    for (std::size_t i = 1; i < f.size(); ++i) {
        if (f[i].size() != c) {
            throw Error(kDimension,
                        std::string(what) + " : les rangées du champ n'ont pas toutes la même longueur (la rangée 0 a " +
                            algebra::elements_text(c) + ", la rangée " + std::to_string(i) + " " + algebra::elements_text(f[i].size()) + ")",
                        where);
        }
    }
    return c;
}

inline void same_shape(const Rows& a, const Rows& b, const char* what, const std::string& where)
{
    const std::size_t ca = columns(a, what, where);
    const std::size_t cb = columns(b, what, where);
    if (a.size() != b.size() || ca != cb) {
        throw Error(kDimension,
                    std::string(what) + " : les deux composantes du champ n'ont pas les mêmes dimensions (" + algebra::shape_text(a.size(), ca) +
                        " et " + algebra::shape_text(b.size(), cb) + ")",
                    where);
    }
}

// Dérivée d'une série à pas constant : différences centrées, d'un seul côté aux deux bouts.
inline Vector derive(const Vector& y, double h)
{
    const std::size_t n = y.size();
    Vector d(n, 0.0);
    if (n < 2) return d;
    d[0] = (y[1] - y[0]) / h;
    d[n - 1] = (y[n - 1] - y[n - 2]) / h;
    for (std::size_t k = 1; k + 1 < n; ++k) d[k] = (y[k + 1] - y[k - 1]) / (2 * h);
    return d;
}

// Dérivée seconde à pas constant : la même différence aux deux bouts qu'au point voisin.
inline Vector derive2(const Vector& y, double h)
{
    const std::size_t n = y.size();
    Vector d(n, 0.0);
    if (n < 3) return d;
    for (std::size_t k = 1; k + 1 < n; ++k) d[k] = (y[k + 1] - 2 * y[k] + y[k - 1]) / (h * h);
    d[0] = d[1];
    d[n - 1] = d[n - 2];
    return d;
}

inline Vector column(const Rows& f, std::size_t j)
{
    Vector c(f.size());
    for (std::size_t i = 0; i < f.size(); ++i) c[i] = f[i][j];
    return c;
}

// Dérivée d'un champ selon x (le long de chaque rangée) ou selon y (le long de chaque colonne).
inline Rows along_x(const Rows& f, double dx, bool second = false)
{
    Rows out(f.size());
    for (std::size_t i = 0; i < f.size(); ++i) out[i] = second ? derive2(f[i], dx) : derive(f[i], dx);
    return out;
}

inline Rows along_y(const Rows& f, std::size_t cols, double dy, bool second = false)
{
    Rows out(f.size(), Vector(cols, 0.0));
    for (std::size_t j = 0; j < cols; ++j) {
        const Vector d = second ? derive2(column(f, j), dy) : derive(column(f, j), dy);
        for (std::size_t i = 0; i < f.size(); ++i) out[i][j] = d[i];
    }
    return out;
}

inline Rows plus(const Rows& a, const Rows& b, double sign)
{
    Rows out(a);
    for (std::size_t i = 0; i < out.size(); ++i)
        for (std::size_t j = 0; j < out[i].size(); ++j) out[i][j] += sign * b[i][j];
    return out;
}

inline bool any_nan(const Vector& x)
{
    for (const double v : x)
        if (std::isnan(v)) return true;
    return false;
}

// Moindres carrés par réflexions de Householder : les coefficients c qui minimisent ‖A c − b‖, A ayant
// n rangées et m colonnes (n ≥ m). Faux si A n'est pas de rang m.
inline bool least_squares(Rows a, Vector b, Vector& c)
{
    const std::size_t n = a.size();
    const std::size_t m = n == 0 ? 0 : a[0].size();
    double scale = 0;
    for (const Vector& row : a)
        for (const double v : row) scale = (std::max)(scale, std::fabs(v));
    for (std::size_t k = 0; k < m; ++k) {
        double norm = 0;
        for (std::size_t i = k; i < n; ++i) norm += a[i][k] * a[i][k];
        norm = std::sqrt(norm);
        if (!(norm > 1e-12 * scale * std::sqrt(size_of(n)))) return false;
        const double alpha = a[k][k] > 0 ? -norm : norm;
        Vector v(n - k);
        for (std::size_t i = k; i < n; ++i) v[i - k] = a[i][k];
        v[0] -= alpha;
        double vv = 0;
        for (const double x : v) vv += x * x;
        if (vv > 0) {
            for (std::size_t j = k; j < m; ++j) {
                double s = 0;
                for (std::size_t i = k; i < n; ++i) s += v[i - k] * a[i][j];
                s = 2 * s / vv;
                for (std::size_t i = k; i < n; ++i) a[i][j] -= s * v[i - k];
            }
            double s = 0;
            for (std::size_t i = k; i < n; ++i) s += v[i - k] * b[i];
            s = 2 * s / vv;
            for (std::size_t i = k; i < n; ++i) b[i] -= s * v[i - k];
        }
    }
    c.assign(m, 0.0);
    for (std::size_t k = m; k-- > 0;) {
        double s = b[k];
        for (std::size_t j = k + 1; j < m; ++j) s -= a[k][j] * c[j];
        c[k] = s / a[k][k];
    }
    return true;
}

// Droite des moindres carrés ; faux si les abscisses sont toutes égales.
inline bool line(const Vector& x, const Vector& y, double& slope, double& intercept)
{
    const double mx = mean(x), my = mean(y);
    double sxx = 0, sxy = 0;
    for (std::size_t k = 0; k < x.size(); ++k) {
        sxx += (x[k] - mx) * (x[k] - mx);
        sxy += (x[k] - mx) * (y[k] - my);
    }
    if (!(sxx > 0)) return false;
    slope = sxy / sxx;
    intercept = my - slope * mx;
    return true;
}

// Coefficient de détermination R² des valeurs ajustées : 1 pour un ajustement exact. Des ordonnées toutes
// égales n'ont pas d'écart à leur moyenne, et R² n'y est pas défini : il vaut 1 si l'ajustement les suit, 0
// sinon. « Égales » et « suit » s'entendent à l'arrondi près, à 10⁻¹² de la plus grande ordonnée : un
// polynôme ajusté sur des valeurs constantes les rend au dernier chiffre près, pas exactement (0.27).
inline double determination(const Vector& y, const Vector& fitted)
{
    const double my = mean(y);
    double res = 0, tot = 0, scale = 0;
    for (std::size_t k = 0; k < y.size(); ++k) {
        res += (y[k] - fitted[k]) * (y[k] - fitted[k]);
        tot += (y[k] - my) * (y[k] - my);
        scale = (std::max)(scale, std::fabs(y[k]));
    }
    const double noise = size_of(y.size()) * (1e-12 * scale) * (1e-12 * scale);
    if (tot <= noise) return res <= noise ? 1.0 : 0.0;
    return 1 - res / tot;
}

}  // namespace analysis

// --- Dérivées et intégrales d'une série --------------------------------------------------------

// Écarts successifs : y[1] − y[0], y[2] − y[1]… ; un élément de moins que la série.
inline Vector successive_differences(const Vector& y)
{
    Vector d;
    for (std::size_t k = 1; k < y.size(); ++k) d.push_back(y[k] - y[k - 1]);
    return d;
}

// Somme cumulée : y[0], y[0] + y[1]…
inline Vector cumulative_sum(const Vector& y)
{
    Vector s(y.size());
    double acc = 0;
    for (std::size_t k = 0; k < y.size(); ++k) s[k] = acc += y[k];
    return s;
}

// Dérivée d'une série prise à pas constant (numpy.gradient).
inline Vector derivative(const Vector& y, double h, const std::string& where = std::string())
{
    analysis::step_ok(h, "dérivée", "pas", where);
    return analysis::derive(y, h);
}

// Dérivée d'une série selon ses abscisses, à pas quelconque : différences centrées du second ordre.
inline Vector derivative_xy(const Vector& x, const Vector& y, const std::string& where = std::string())
{
    analysis::same_length(x, y, "dérivée selon des abscisses", where);
    analysis::monotonic(x, "dérivée selon des abscisses", where);
    const std::size_t n = y.size();
    Vector d(n, 0.0);
    if (n < 2) return d;
    d[0] = (y[1] - y[0]) / (x[1] - x[0]);
    d[n - 1] = (y[n - 1] - y[n - 2]) / (x[n - 1] - x[n - 2]);
    for (std::size_t k = 1; k + 1 < n; ++k) {
        const double a = x[k] - x[k - 1];
        const double b = x[k + 1] - x[k];
        d[k] = (a * a * y[k + 1] + (b * b - a * a) * y[k] - b * b * y[k - 1]) / (a * b * (a + b));
    }
    return d;
}

// Intégrale par la méthode des trapèzes, à pas constant ; 0 pour moins de deux valeurs.
inline double integral(const Vector& y, double h)
{
    double s = 0;
    for (std::size_t k = 1; k < y.size(); ++k) s += (y[k - 1] + y[k]) / 2;
    return s * h;
}

// Intégrale par la méthode des trapèzes, selon des abscisses quelconques.
inline double integral_xy(const Vector& x, const Vector& y, const std::string& where = std::string())
{
    analysis::same_length(x, y, "intégrale selon des abscisses", where);
    double s = 0;
    for (std::size_t k = 1; k < y.size(); ++k) s += (x[k] - x[k - 1]) * (y[k - 1] + y[k]) / 2;
    return s;
}

// Intégrale par la méthode de Simpson, à pas constant. Pour un nombre pair de valeurs, le dernier
// intervalle suit la parabole des trois dernières (comme scipy.integrate.simpson).
inline double simpson(const Vector& y, double h)
{
    const std::size_t n = y.size();
    if (n < 2) return 0;
    if (n == 2) return h * (y[0] + y[1]) / 2;
    const std::size_t last = n % 2 == 1 ? n - 1 : n - 2;   // fin de la partie de Simpson : un nombre pair d'intervalles
    double s = y[0] + y[last];
    for (std::size_t k = 1; k < last; ++k) s += (k % 2 == 1 ? 4 : 2) * y[k];
    s *= h / 3;
    if (last != n - 1) s += h * (-y[n - 3] + 8 * y[n - 2] + 5 * y[n - 1]) / 12;
    return s;
}

// Intégrale cumulée par les trapèzes : 0, puis l'aire jusqu'à chaque point.
inline Vector cumulative_integral(const Vector& y, double h)
{
    Vector s(y.size(), 0.0);
    for (std::size_t k = 1; k < y.size(); ++k) s[k] = s[k - 1] + h * (y[k - 1] + y[k]) / 2;
    return s;
}

// --- Champs sur une grille -----------------------------------------------------------------------

// Gradient d'un champ scalaire : ∂f/∂x le long des rangées, ∂f/∂y le long des colonnes.
inline void gradient(const Rows& f, double dx, double dy, Rows& gx, Rows& gy, const std::string& where = std::string())
{
    analysis::step_ok(dx, "gradient", "pas dx", where);
    analysis::step_ok(dy, "gradient", "pas dy", where);
    const std::size_t cols = analysis::columns(f, "gradient", where);
    gx = analysis::along_x(f, dx);
    gy = analysis::along_y(f, cols, dy);
}

// Divergence d'un champ de vecteurs (Fx, Fy) : ∂Fx/∂x + ∂Fy/∂y.
inline Rows divergence(const Rows& fx, const Rows& fy, double dx, double dy, const std::string& where = std::string())
{
    analysis::step_ok(dx, "divergence", "pas dx", where);
    analysis::step_ok(dy, "divergence", "pas dy", where);
    analysis::same_shape(fx, fy, "divergence", where);
    const std::size_t cols = fx.empty() ? 0 : fx[0].size();
    return analysis::plus(analysis::along_x(fx, dx), analysis::along_y(fy, cols, dy), 1);
}

// Rotationnel d'un champ de vecteurs plan (Fx, Fy) : sa composante selon z, ∂Fy/∂x − ∂Fx/∂y.
inline Rows curl(const Rows& fx, const Rows& fy, double dx, double dy, const std::string& where = std::string())
{
    analysis::step_ok(dx, "rotationnel", "pas dx", where);
    analysis::step_ok(dy, "rotationnel", "pas dy", where);
    analysis::same_shape(fx, fy, "rotationnel", where);
    const std::size_t cols = fx.empty() ? 0 : fx[0].size();
    return analysis::plus(analysis::along_x(fy, dx), analysis::along_y(fx, cols, dy), -1);
}

// Laplacien d'un champ scalaire : ∂²f/∂x² + ∂²f/∂y², par différences centrées (il faut trois points par
// axe ; aux bords, la valeur du point voisin).
inline Rows laplacian(const Rows& f, double dx, double dy, const std::string& where = std::string())
{
    analysis::step_ok(dx, "laplacien", "pas dx", where);
    analysis::step_ok(dy, "laplacien", "pas dy", where);
    const std::size_t cols = analysis::columns(f, "laplacien", where);
    return analysis::plus(analysis::along_x(f, dx, true), analysis::along_y(f, cols, dy, true), 1);
}

// --- Statistiques ---------------------------------------------------------------------------------

// Moyenne, écart type et variance ; sur un échantillon, la variance divise par n − 1 (0 pour moins de
// deux valeurs), sur une population entière par n. Tout vaut 0 pour une série vide.
inline void deviation(const Vector& x, bool sample, double& m, double& sd, double& var)
{
    m = mean(x);
    var = 0;
    if (x.empty() || (sample && x.size() < 2)) {
        sd = 0;
        return;
    }
    double ss = 0;
    for (const double v : x) ss += (v - m) * (v - m);
    var = ss / analysis::size_of(sample ? x.size() - 1 : x.size());
    sd = std::sqrt(var);
}

// Centile p (de 0 à 100), par interpolation entre les deux valeurs qui l'encadrent (numpy.percentile) ;
// 0 pour une série vide, « pas un nombre » si la série en contient un. p est ramené entre 0 et 100.
inline double percentile(Vector x, double p)
{
    if (x.empty()) return 0;
    if (analysis::any_nan(x) || std::isnan(p)) return std::numeric_limits<double>::quiet_NaN();
    p = (std::min)(100.0, (std::max)(0.0, p));
    std::sort(x.begin(), x.end());
    const double rank = p / 100 * analysis::size_of(x.size() - 1);
    const std::size_t lo = static_cast<std::size_t>(std::floor(rank));
    if (lo + 1 >= x.size()) return x.back();
    const double t = rank - analysis::size_of(lo);
    return x[lo] + t * (x[lo + 1] - x[lo]);
}

// Médiane : le centile 50.
inline double median(const Vector& x)
{
    return percentile(x, 50);
}

// Valeur efficace : la racine de la moyenne des carrés ; 0 pour une série vide.
inline double rms(const Vector& x)
{
    if (x.empty()) return 0;
    double s = 0;
    for (const double v : x) s += v * v;
    return std::sqrt(s / analysis::size_of(x.size()));
}

// Histogramme en « classes » intervalles égaux, du minimum au maximum (le maximum compte dans la
// dernière classe, comme numpy.histogram) : l'effectif de chaque classe et son centre. Les valeurs qui
// ne sont pas des nombres finis ne comptent pas. Toutes égales, les classes couvrent la valeur ± 0,5 ;
// une série vide, l'intervalle de 0 à 1.
inline void histogram(const Vector& x, int32_t classes, std::vector<int32_t>& counts, Vector& centers, const std::string& where = std::string())
{
    if (classes < 1 || classes > 1000000)
        throw Error(kBadValue, "histogramme : le nombre de classes doit aller de 1 à 1 000 000 (" + std::to_string(classes) + " reçu)", where);
    const std::size_t n = static_cast<std::size_t>(classes);
    double lo = std::numeric_limits<double>::infinity(), hi = -lo;
    for (const double v : x) {
        if (!std::isfinite(v)) continue;
        lo = (std::min)(lo, v);
        hi = (std::max)(hi, v);
    }
    if (lo > hi) {
        lo = 0;
        hi = 1;
    } else if (lo == hi) {
        lo -= 0.5;
        hi += 0.5;
    }
    Vector edges(n + 1);
    const double step = (hi - lo) / analysis::size_of(n);
    for (std::size_t k = 0; k <= n; ++k) edges[k] = lo + analysis::size_of(k) * step;
    edges[n] = hi;
    counts.assign(n, 0);
    centers.assign(n, 0.0);
    for (std::size_t k = 0; k < n; ++k) centers[k] = (edges[k] + edges[k + 1]) / 2;
    for (const double v : x) {
        if (!std::isfinite(v)) continue;
        // Le calcul de numpy, à l'arrondi près : la position dans l'intervalle, puis la correction aux bords.
        std::size_t k = static_cast<std::size_t>((std::min)(analysis::size_of(n), (std::max)(0.0, (v - lo) / (hi - lo) * analysis::size_of(n))));
        if (k == n) --k;
        if (v < edges[k] && k > 0) --k;
        else if (k + 1 < n && v >= edges[k + 1]) ++k;
        ++counts[k];
    }
}

// Covariance (sur un échantillon : divisée par n − 1) et coefficient de corrélation de Pearson, entre −1
// et 1. Moins de deux points donnent 0 et 0 ; une série constante, une corrélation de 0.
inline void covariance(const Vector& x, const Vector& y, double& cov, double& r, const std::string& where = std::string())
{
    analysis::same_length(x, y, "covariance", where);
    cov = 0;
    r = 0;
    if (x.size() < 2) return;
    const double mx = mean(x), my = mean(y);
    double sxy = 0, sxx = 0, syy = 0;
    for (std::size_t k = 0; k < x.size(); ++k) {
        sxy += (x[k] - mx) * (y[k] - my);
        sxx += (x[k] - mx) * (x[k] - mx);
        syy += (y[k] - my) * (y[k] - my);
    }
    cov = sxy / analysis::size_of(x.size() - 1);
    if (sxx > 0 && syy > 0) r = (std::max)(-1.0, (std::min)(1.0, sxy / std::sqrt(sxx * syy)));
}

// --- Interpolation et ajustement --------------------------------------------------------------------

// Interpolation linéaire en x d'une courbe donnée par ses points (xs croissants) ; hors de la courbe, la
// valeur du bout le plus proche (numpy.interp).
inline double interpolate(const Vector& xs, const Vector& ys, double x, const std::string& where = std::string())
{
    analysis::same_length(xs, ys, "interpoler", where);
    if (xs.empty()) throw Error(kDimension, "interpoler : la courbe n'a aucun point", where);
    analysis::increasing(xs, "interpoler", where);
    if (std::isnan(x)) return x;
    if (x <= xs.front()) return ys.front();
    if (x >= xs.back()) return ys.back();
    const std::size_t k = static_cast<std::size_t>(std::upper_bound(xs.begin(), xs.end(), x) - xs.begin());
    const double t = (x - xs[k - 1]) / (xs[k] - xs[k - 1]);
    return ys[k - 1] + t * (ys[k] - ys[k - 1]);
}

// Interpolation par une spline cubique naturelle (dérivée seconde nulle aux deux bouts, comme
// scipy.interpolate.CubicSpline avec bc_type="natural") ; hors de la courbe, la valeur du bout le plus
// proche. Deux points donnent une droite.
inline double spline(const Vector& xs, const Vector& ys, double x, const std::string& where = std::string())
{
    analysis::same_length(xs, ys, "spline cubique", where);
    if (xs.empty()) throw Error(kDimension, "spline cubique : la courbe n'a aucun point", where);
    analysis::increasing(xs, "spline cubique", where);
    const std::size_t n = xs.size();
    if (std::isnan(x)) return x;
    if (x <= xs.front()) return ys.front();
    if (x >= xs.back()) return ys.back();
    // Dérivées secondes aux points intérieurs : système tridiagonal, résolu par l'algorithme de Thomas.
    Vector m(n, 0.0);
    if (n >= 3) {
        Vector c(n, 0.0), d(n, 0.0);
        for (std::size_t i = 1; i + 1 < n; ++i) {
            const double h0 = xs[i] - xs[i - 1];
            const double h1 = xs[i + 1] - xs[i];
            const double rhs = 6 * ((ys[i + 1] - ys[i]) / h1 - (ys[i] - ys[i - 1]) / h0);
            const double diag = 2 * (h0 + h1) - h0 * c[i - 1];
            c[i] = h1 / diag;
            d[i] = (rhs - h0 * d[i - 1]) / diag;
        }
        for (std::size_t i = n - 1; i-- > 1;) m[i] = d[i] - c[i] * m[i + 1];
    }
    const std::size_t k = static_cast<std::size_t>(std::upper_bound(xs.begin(), xs.end(), x) - xs.begin());
    const double h = xs[k] - xs[k - 1];
    const double a = (xs[k] - x) / h;
    const double b = (x - xs[k - 1]) / h;
    return a * ys[k - 1] + b * ys[k] + ((a * a * a - a) * m[k - 1] + (b * b * b - b) * m[k]) * h * h / 6;
}

// Ajustement d'une droite y = pente · x + ordonnée à l'origine, par les moindres carrés, avec son R².
inline void linear_fit(const Vector& x, const Vector& y, double& slope, double& intercept, double& r2, const std::string& where = std::string())
{
    analysis::same_length(x, y, "ajustement linéaire", where);
    if (x.size() < 2) throw Error(kSingular, "ajustement linéaire : il faut au moins deux points (" + algebra::count_text(x.size()) + " reçu)", where);
    if (!analysis::line(x, y, slope, intercept))
        throw Error(kSingular, "ajustement linéaire : les points ont tous la même abscisse, la pente n'est pas définie", where);
    Vector fitted(x.size());
    for (std::size_t k = 0; k < x.size(); ++k) fitted[k] = slope * x[k] + intercept;
    r2 = analysis::determination(y, fitted);
}

// Valeur d'un polynôme de coefficients c[0] + c[1] x + c[2] x² + …, par le schéma de Horner.
inline double polynomial_value(const Vector& c, double x)
{
    double s = 0;
    for (std::size_t k = c.size(); k-- > 0;) s = s * x + c[k];
    return s;
}

// Ajustement d'un polynôme de degré donné par les moindres carrés : ses coefficients, du terme constant
// au plus haut degré, et le R². Le temps du calcul, les abscisses sont ramenées entre −1 et 1, pour la
// précision : divisées par leur plus grande valeur absolue si elles entourent 0, centrées sinon.
inline void polynomial_fit(const Vector& x, const Vector& y, int32_t degree, Vector& coefs, double& r2, const std::string& where = std::string())
{
    analysis::same_length(x, y, "ajustement polynomial", where);
    if (degree < 0 || degree > 20)
        throw Error(kBadValue, "ajustement polynomial : le degré doit aller de 0 à 20 (" + std::to_string(degree) + " reçu)", where);
    const std::size_t m = static_cast<std::size_t>(degree) + 1;
    if (x.size() < m)
        throw Error(kSingular,
                    "ajustement polynomial : il faut au moins " + std::to_string(m) + " points pour un degré " + std::to_string(degree) + " (" +
                        algebra::count_text(x.size()) + " reçus)",
                    where);
    double lo = x[0], hi = x[0];
    for (const double v : x) {
        lo = (std::min)(lo, v);
        hi = (std::max)(hi, v);
    }
    const double center = lo <= 0 && hi >= 0 ? 0.0 : (lo + hi) / 2;
    const double spread = center == 0 ? (std::max)(-lo, hi) : (hi - lo) / 2;
    const double half = spread > 0 ? spread : 1;
    Rows a(x.size(), Vector(m, 1.0));
    for (std::size_t i = 0; i < x.size(); ++i) {
        const double t = (x[i] - center) / half;
        for (std::size_t k = 1; k < m; ++k) a[i][k] = a[i][k - 1] * t;
    }
    Vector u;   // coefficients en t = (x − centre) / demi-étendue
    if (!analysis::least_squares(a, y, u))
        throw Error(kSingular,
                    "ajustement polynomial : les abscisses ne sont pas assez distinctes pour fixer un polynôme de degré " + std::to_string(degree),
                    where);
    Vector fitted(x.size());
    for (std::size_t i = 0; i < x.size(); ++i) fitted[i] = polynomial_value(u, (x[i] - center) / half);
    r2 = analysis::determination(y, fitted);
    // Retour aux puissances de x : ((x − c) / s)^k = s^−k Σ C(k, j) x^j (−c)^(k − j).
    coefs.assign(m, 0.0);
    for (std::size_t k = 0; k < m; ++k) {
        double binom = 1;   // C(k, j), de j = 0 à k
        for (std::size_t j = 0; j <= k; ++j) {
            coefs[j] += u[k] * binom * std::pow(-center, analysis::size_of(k - j)) / std::pow(half, analysis::size_of(k));
            binom = binom * analysis::size_of(k - j) / analysis::size_of(j + 1);
        }
    }
}

// Ajustement d'une exponentielle y = a · e^(b · x), par les moindres carrés sur ln y : il faut des
// ordonnées positives. Le R² se calcule sur y.
inline void exponential_fit(const Vector& x, const Vector& y, double& a, double& b, double& r2, const std::string& where = std::string())
{
    analysis::same_length(x, y, "ajustement exponentiel", where);
    Vector ly(y.size());
    for (std::size_t k = 0; k < y.size(); ++k) {
        if (!(y[k] > 0))
            throw Error(kBadValue,
                        "ajustement exponentiel : les ordonnées doivent être positives (" + to_string(y[k]) + " à l'indice " + std::to_string(k) + ")",
                        where);
        ly[k] = std::log(y[k]);
    }
    if (x.size() < 2)
        throw Error(kSingular, "ajustement exponentiel : il faut au moins deux points (" + algebra::count_text(x.size()) + " reçu)", where);
    double lna = 0;
    if (!analysis::line(x, ly, b, lna))
        throw Error(kSingular, "ajustement exponentiel : les points ont tous la même abscisse, la croissance n'est pas définie", where);
    a = std::exp(lna);
    Vector fitted(x.size());
    for (std::size_t k = 0; k < x.size(); ++k) fitted[k] = a * std::exp(b * x[k]);
    r2 = analysis::determination(y, fitted);
}

}  // namespace flrt
