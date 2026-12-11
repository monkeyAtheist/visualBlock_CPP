// fl_algebra.h — vecteurs et matrices, pour les blocs de la famille « Algèbre » (0.15).
//
// Un vecteur est un tableau de flottants ; une matrice, un tableau de tableaux de flottants, rangée par
// rangée, toutes de même longueur. Contrairement à un indice hors d'un tableau, des dimensions qui ne
// s'accordent pas n'ont pas de résultat raisonnable à rendre : elles lèvent une erreur de code −5. Un
// calcul qui n'a pas de sens, l'inverse d'une matrice singulière ou la direction d'un vecteur nul,
// lève une erreur de code −6. Le message dit le calcul et les dimensions reçues.
//
// En-tête seul, C++17, sans dépendance externe. Copié tel quel dans build/gen.

#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "fl_runtime.h"

namespace flrt {

constexpr int32_t kDimension = -5;   // des dimensions qui ne s'accordent pas
constexpr int32_t kSingular = -6;    // une matrice singulière, un vecteur nul

using Vector = std::vector<double>;
using Matrix = std::vector<std::vector<double>>;

namespace algebra {

inline std::string count_text(std::size_t n)
{
    return std::to_string(n);
}

// « 1 élément », « 3 éléments ».
inline std::string elements_text(std::size_t n)
{
    return std::to_string(n) + (n == 1 ? " élément" : " éléments");
}

inline std::string shape_text(std::size_t rows, std::size_t cols)
{
    return std::to_string(rows) + " × " + std::to_string(cols);
}

// Nombre de colonnes d'une matrice ; erreur si ses rangées n'ont pas toutes la même longueur. Une
// matrice sans rangée a zéro colonne.
inline std::size_t columns(const Matrix& a, const char* what, const std::string& where)
{
    const std::size_t c = a.empty() ? 0 : a[0].size();
    for (std::size_t i = 1; i < a.size(); ++i) {
        if (a[i].size() != c) {
            throw Error(kDimension,
                        std::string(what) + " : les rangées de la matrice n'ont pas toutes la même longueur (la rangée " +
                            count_text(i) + " a " + elements_text(a[i].size()) + ", la rangée 0 en a " + count_text(c) + ")",
                        where);
        }
    }
    return c;
}

inline std::size_t square_size(const Matrix& a, const char* what, const std::string& where)
{
    const std::size_t c = columns(a, what, where);
    if (c != a.size()) throw Error(kDimension, std::string(what) + " : la matrice n'est pas carrée (" + shape_text(a.size(), c) + ")", where);
    return c;
}

inline void same_size(const Vector& u, const Vector& v, const char* what, const std::string& where)
{
    if (u.size() != v.size()) {
        throw Error(kDimension,
                    std::string(what) + " : les vecteurs n'ont pas la même taille (" + count_text(u.size()) + " et " + count_text(v.size()) + ")",
                    where);
    }
}

// Élimination de Gauss-Jordan avec recherche partielle du pivot : a (n × n) devient l'identité, et b
// (n rangées) subit les mêmes opérations, devenant a⁻¹ · b. Faux si a est singulière : un pivot qui ne
// dépasse pas n · ε fois le plus grand de ses coefficients, en valeur absolue (ou qui n'est pas un nombre).
inline bool gauss_jordan(Matrix a, Matrix& b)
{
    const std::size_t n = a.size();
    double scale = 0;
    for (const auto& row : a)
        for (const double x : row) scale = (std::max)(scale, std::fabs(x));
    const double tiny = static_cast<double>(n) * std::numeric_limits<double>::epsilon() * scale;
    for (std::size_t col = 0; col < n; ++col) {
        std::size_t pivot = col;
        for (std::size_t r = col + 1; r < n; ++r)
            if (std::fabs(a[r][col]) > std::fabs(a[pivot][col])) pivot = r;
        if (!(std::fabs(a[pivot][col]) > tiny)) return false;
        std::swap(a[col], a[pivot]);
        std::swap(b[col], b[pivot]);
        const double p = a[col][col];
        for (double& x : a[col]) x /= p;
        for (double& x : b[col]) x /= p;
        for (std::size_t r = 0; r < n; ++r) {
            const double f = a[r][col];
            if (r == col || f == 0) continue;
            for (std::size_t k = 0; k < n; ++k) a[r][k] -= f * a[col][k];
            for (std::size_t k = 0; k < b[r].size(); ++k) b[r][k] -= f * b[col][k];
        }
    }
    return true;
}

}  // namespace algebra

// --- Vecteurs -------------------------------------------------------------------------------

inline double dot_product(const Vector& u, const Vector& v, const std::string& where = std::string())
{
    algebra::same_size(u, v, "produit scalaire", where);
    double s = 0;
    for (std::size_t k = 0; k < u.size(); ++k) s += u[k] * v[k];
    return s;
}

// Produit vectoriel, en trois dimensions seulement.
inline Vector cross_product(const Vector& u, const Vector& v, const std::string& where = std::string())
{
    if (u.size() != 3 || v.size() != 3) {
        throw Error(kDimension,
                    "produit vectoriel : il faut deux vecteurs de 3 éléments (" + algebra::count_text(u.size()) + " et " +
                        algebra::count_text(v.size()) + " reçus)",
                    where);
    }
    return {u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]};
}

// Norme euclidienne : la longueur du vecteur.
inline double vector_norm(const Vector& v)
{
    double s = 0;
    for (const double x : v) s += x * x;
    return std::sqrt(s);
}

// Vecteur de même direction et de longueur 1.
inline Vector unit_vector(const Vector& v, const std::string& where = std::string())
{
    const double n = vector_norm(v);
    if (!(n > 0)) throw Error(kSingular, "vecteur unitaire : le vecteur est nul, il n'a pas de direction", where);
    Vector out(v);
    for (double& x : out) x /= n;
    return out;
}

// Angle entre deux vecteurs, en radians, de 0 à π.
inline double angle_between(const Vector& u, const Vector& v, const std::string& where = std::string())
{
    algebra::same_size(u, v, "angle entre deux vecteurs", where);
    const double nu = vector_norm(u);
    const double nv = vector_norm(v);
    if (!(nu > 0) || !(nv > 0)) throw Error(kSingular, "angle entre deux vecteurs : un vecteur nul n'a pas de direction", where);
    double c = dot_product(u, v) / (nu * nv);
    if (c > 1) c = 1;
    if (c < -1) c = -1;
    return std::acos(c);
}

// --- Matrices -------------------------------------------------------------------------------

inline Matrix mat_mul(const Matrix& a, const Matrix& b, const std::string& where = std::string())
{
    const std::size_t inner = algebra::columns(a, "produit de matrices", where);
    const std::size_t cols = algebra::columns(b, "produit de matrices", where);
    if (inner != b.size()) {
        throw Error(kDimension,
                    "produit de matrices : " + algebra::shape_text(a.size(), inner) + " par " + algebra::shape_text(b.size(), cols) +
                        " (la première doit avoir autant de colonnes que la seconde a de rangées)",
                    where);
    }
    Matrix out(a.size(), Vector(cols, 0.0));
    for (std::size_t i = 0; i < a.size(); ++i)
        for (std::size_t k = 0; k < inner; ++k) {
            const double x = a[i][k];
            for (std::size_t j = 0; j < cols; ++j) out[i][j] += x * b[k][j];
        }
    return out;
}

inline Vector mat_vec(const Matrix& a, const Vector& v, const std::string& where = std::string())
{
    const std::size_t inner = algebra::columns(a, "matrice fois vecteur", where);
    if (inner != v.size()) {
        throw Error(kDimension,
                    "matrice fois vecteur : " + algebra::shape_text(a.size(), inner) + " par un vecteur de " + algebra::elements_text(v.size()) +
                        " (le vecteur doit en avoir autant que la matrice a de colonnes)",
                    where);
    }
    Vector out(a.size(), 0.0);
    for (std::size_t i = 0; i < a.size(); ++i)
        for (std::size_t k = 0; k < inner; ++k) out[i] += a[i][k] * v[k];
    return out;
}

inline Matrix transposed(const Matrix& a, const std::string& where = std::string())
{
    const std::size_t cols = algebra::columns(a, "transposée", where);
    Matrix out(cols, Vector(a.size(), 0.0));
    for (std::size_t i = 0; i < a.size(); ++i)
        for (std::size_t j = 0; j < cols; ++j) out[j][i] = a[i][j];
    return out;
}

// Matrice identité n × n ; vide pour n ≤ 0.
inline Matrix identity_matrix(int32_t n)
{
    const std::size_t size = n > 0 ? static_cast<std::size_t>(n) : 0;
    Matrix out(size, Vector(size, 0.0));
    for (std::size_t i = 0; i < size; ++i) out[i][i] = 1.0;
    return out;
}

// Nombre de rangées et de colonnes.
inline int32_t rows_of(const Matrix& a)
{
    return static_cast<int32_t>(a.size());
}

inline int32_t columns_of(const Matrix& a, const std::string& where = std::string())
{
    return static_cast<int32_t>(algebra::columns(a, "dimensions d'une matrice", where));
}

inline double matrix_trace(const Matrix& a, const std::string& where = std::string())
{
    const std::size_t n = algebra::square_size(a, "trace", where);
    double s = 0;
    for (std::size_t i = 0; i < n; ++i) s += a[i][i];
    return s;
}

// Déterminant, par élimination de Gauss avec recherche partielle du pivot. 1 pour une matrice vide ;
// 0 pour une matrice singulière, sans erreur.
inline double determinant(const Matrix& m, const std::string& where = std::string())
{
    const std::size_t n = algebra::square_size(m, "déterminant", where);
    Matrix a = m;
    double det = 1;
    for (std::size_t col = 0; col < n; ++col) {
        std::size_t pivot = col;
        for (std::size_t r = col + 1; r < n; ++r)
            if (std::fabs(a[r][col]) > std::fabs(a[pivot][col])) pivot = r;
        if (a[pivot][col] == 0) return 0;
        if (pivot != col) {
            std::swap(a[col], a[pivot]);
            det = -det;
        }
        det *= a[col][col];
        for (std::size_t r = col + 1; r < n; ++r) {
            const double f = a[r][col] / a[col][col];
            if (f == 0) continue;
            for (std::size_t k = col; k < n; ++k) a[r][k] -= f * a[col][k];
        }
    }
    return det;
}

inline Matrix inverse_matrix(const Matrix& a, const std::string& where = std::string())
{
    const std::size_t n = algebra::square_size(a, "inverse", where);
    Matrix out = identity_matrix(static_cast<int32_t>(n));
    if (!algebra::gauss_jordan(a, out)) throw Error(kSingular, "inverse : la matrice est singulière, elle n'a pas d'inverse", where);
    return out;
}

// Solution x de a · x = b, pour une matrice carrée.
inline Vector solve_system(const Matrix& a, const Vector& b, const std::string& where = std::string())
{
    const std::size_t n = algebra::square_size(a, "résolution d'un système", where);
    if (b.size() != n) {
        throw Error(kDimension,
                    "résolution d'un système : une matrice " + algebra::shape_text(n, n) + " et un second membre de " +
                        algebra::elements_text(b.size()) + " (il en faut " + algebra::count_text(n) + ")",
                    where);
    }
    Matrix rhs(n, Vector(1, 0.0));
    for (std::size_t i = 0; i < n; ++i) rhs[i][0] = b[i];
    if (!algebra::gauss_jordan(a, rhs))
        throw Error(kSingular, "résolution d'un système : la matrice est singulière, le système n'a pas de solution unique", where);
    Vector x(n, 0.0);
    for (std::size_t i = 0; i < n; ++i) x[i] = rhs[i][0];
    return x;
}

}  // namespace flrt
