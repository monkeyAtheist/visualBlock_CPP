// fl_algebra.h — vecteurs et matrices, pour les blocs de la famille « Algèbre » (0.15) ; la matrice
// est une classe depuis la 0.19.
//
// Un vecteur est un tableau de flottants. Une matrice, flrt::Matrix, garde ses valeurs d'un seul tenant,
// rangée par rangée : ses rangées ont toutes la même longueur. Elle s'écrit comme on l'écrirait à la
// main : une constante flrt::Matrix m{{1.0, 2.0}, {3.0, 4.0}}, les opérateurs A + B, A - B, -A, A * B
// (le produit matriciel), A * v (un vecteur), k * A, A * k et A / k (un nombre), A + k et A - k (un
// nombre ajouté à chaque élément, comme dans MATLAB), et ses propriétés et méthodes A.rows(), A.cols(),
// A(i, j), A.det(), A.inverse()…
//
// Contrairement à un indice hors d'un tableau, des dimensions qui ne s'accordent pas n'ont pas de
// résultat raisonnable à rendre : elles lèvent une erreur de code −5. Un calcul qui n'a pas de sens,
// l'inverse d'une matrice singulière ou la direction d'un vecteur nul, lève une erreur de code −6. Le
// message dit le calcul et les dimensions reçues ; une méthode qui reçoit « where » dit aussi d'où vient
// l'erreur, ce qu'un opérateur ne peut pas recevoir.
//
// En-tête seul, C++17, sans dépendance externe. Copié tel quel dans build/gen.

#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <initializer_list>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "fl_runtime.h"

namespace flrt {

constexpr int32_t kDimension = -5;   // des dimensions qui ne s'accordent pas
constexpr int32_t kSingular = -6;    // une matrice singulière, un vecteur nul

using Vector = std::vector<double>;
using Rows = std::vector<std::vector<double>>;   // un tableau à deux dimensions, rangée par rangée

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

inline void same_size(const Vector& u, const Vector& v, const char* what, const std::string& where)
{
    if (u.size() != v.size()) {
        throw Error(kDimension,
                    std::string(what) + " : les vecteurs n'ont pas la même taille (" + count_text(u.size()) + " et " + count_text(v.size()) + ")",
                    where);
    }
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

class Matrix {
public:
    // Une matrice vide : 0 × 0.
    Matrix() = default;

    // Une constante, rangée par rangée : flrt::Matrix m{{1.0, 2.0}, {3.0, 4.0}}. Des rangées de longueurs
    // différentes lèvent une erreur −5 (l'éditeur ne laisse pas en écrire).
    Matrix(std::initializer_list<std::initializer_list<double>> table)
    {
        rows_ = table.size();
        cols_ = table.size() ? table.begin()->size() : 0;
        values_.reserve(rows_ * cols_);
        std::size_t i = 0;
        for (const auto& line : table) {
            if (line.size() != cols_) throw ragged("matrice", i, line.size());
            values_.insert(values_.end(), line.begin(), line.end());
            ++i;
        }
    }

    // Un tableau à deux dimensions : ses rangées doivent avoir la même longueur (erreur −5 sinon).
    explicit Matrix(const Rows& table, const std::string& where = std::string())
    {
        rows_ = table.size();
        cols_ = table.empty() ? 0 : table[0].size();
        values_.reserve(rows_ * cols_);
        for (std::size_t i = 0; i < rows_; ++i) {
            if (table[i].size() != cols_) throw ragged("tableau en matrice", i, table[i].size(), where);
            values_.insert(values_.end(), table[i].begin(), table[i].end());
        }
    }

    // Matrice de zéros, r × c (une dimension négative compte pour zéro).
    static Matrix zeros(int32_t r, int32_t c)
    {
        Matrix m;
        m.rows_ = r > 0 ? static_cast<std::size_t>(r) : 0;
        m.cols_ = c > 0 ? static_cast<std::size_t>(c) : 0;
        m.values_.assign(m.rows_ * m.cols_, 0.0);
        return m;
    }

    // Matrice identité n × n ; vide pour n ≤ 0.
    static Matrix identity(int32_t n)
    {
        Matrix m = zeros(n, n);
        for (std::size_t i = 0; i < m.rows_; ++i) m.at(i, i) = 1.0;
        return m;
    }

    // Nombre de rangées et de colonnes.
    int32_t rows() const { return static_cast<int32_t>(rows_); }
    int32_t cols() const { return static_cast<int32_t>(cols_); }
    bool is_square() const { return rows_ == cols_; }

    // Élément de la rangée i et de la colonne j (à partir de 0) ; hors de la matrice, 0, comme un
    // indice hors d'un tableau.
    double operator()(int32_t i, int32_t j) const
    {
        if (i < 0 || j < 0 || static_cast<std::size_t>(i) >= rows_ || static_cast<std::size_t>(j) >= cols_) return 0.0;
        return at(static_cast<std::size_t>(i), static_cast<std::size_t>(j));
    }

    // Une rangée, une colonne ; hors de la matrice, un tableau vide.
    Vector row(int32_t i) const
    {
        if (i < 0 || static_cast<std::size_t>(i) >= rows_) return Vector();
        const auto first = values_.begin() + static_cast<std::ptrdiff_t>(static_cast<std::size_t>(i) * cols_);
        return Vector(first, first + static_cast<std::ptrdiff_t>(cols_));
    }

    Vector col(int32_t j) const
    {
        if (j < 0 || static_cast<std::size_t>(j) >= cols_) return Vector();
        Vector out(rows_);
        for (std::size_t i = 0; i < rows_; ++i) out[i] = at(i, static_cast<std::size_t>(j));
        return out;
    }

    // La matrice en tableau à deux dimensions, rangée par rangée.
    Rows to_array() const
    {
        Rows out(rows_);
        for (std::size_t i = 0; i < rows_; ++i) out[i] = row(static_cast<int32_t>(i));
        return out;
    }

    Matrix transposed() const
    {
        Matrix out;
        out.rows_ = cols_;
        out.cols_ = rows_;
        out.values_.assign(values_.size(), 0.0);
        for (std::size_t i = 0; i < rows_; ++i)
            for (std::size_t j = 0; j < cols_; ++j) out.at(j, i) = at(i, j);
        return out;
    }

    // Somme des éléments de la diagonale, d'une matrice carrée.
    double trace(const std::string& where = std::string()) const
    {
        square("trace", where);
        double s = 0;
        for (std::size_t i = 0; i < rows_; ++i) s += at(i, i);
        return s;
    }

    // Déterminant, par élimination de Gauss avec recherche partielle du pivot. 1 pour une matrice vide ;
    // 0 pour une matrice singulière, sans erreur.
    double det(const std::string& where = std::string()) const
    {
        square("déterminant", where);
        const std::size_t n = rows_;
        Matrix a = *this;
        double d = 1;
        for (std::size_t c = 0; c < n; ++c) {
            std::size_t pivot = c;
            for (std::size_t r = c + 1; r < n; ++r)
                if (std::fabs(a.at(r, c)) > std::fabs(a.at(pivot, c))) pivot = r;
            if (a.at(pivot, c) == 0) return 0;
            if (pivot != c) {
                a.swap_rows(c, pivot);
                d = -d;
            }
            d *= a.at(c, c);
            for (std::size_t r = c + 1; r < n; ++r) {
                const double f = a.at(r, c) / a.at(c, c);
                if (f == 0) continue;
                for (std::size_t k = c; k < n; ++k) a.at(r, k) -= f * a.at(c, k);
            }
        }
        return d;
    }

    Matrix inverse(const std::string& where = std::string()) const
    {
        square("inverse", where);
        Matrix out = identity(rows());
        if (!gauss_jordan(*this, out)) throw Error(kSingular, "inverse : la matrice est singulière, elle n'a pas d'inverse", where);
        return out;
    }

    // Solution x de A · x = b, pour une matrice carrée.
    Vector solve(const Vector& b, const std::string& where = std::string()) const
    {
        square("résolution d'un système", where);
        const std::size_t n = rows_;
        if (b.size() != n) {
            throw Error(kDimension,
                        "résolution d'un système : une matrice " + algebra::shape_text(n, n) + " et un second membre de " +
                            algebra::elements_text(b.size()) + " (il en faut " + algebra::count_text(n) + ")",
                        where);
        }
        Matrix rhs = zeros(static_cast<int32_t>(n), 1);
        for (std::size_t i = 0; i < n; ++i) rhs.at(i, 0) = b[i];
        if (!gauss_jordan(*this, rhs))
            throw Error(kSingular, "résolution d'un système : la matrice est singulière, le système n'a pas de solution unique", where);
        return rhs.col(0);
    }

    friend bool operator==(const Matrix& a, const Matrix& b)
    {
        return a.rows_ == b.rows_ && a.cols_ == b.cols_ && a.values_ == b.values_;
    }
    friend bool operator!=(const Matrix& a, const Matrix& b) { return !(a == b); }

    friend Matrix operator+(const Matrix& a, const Matrix& b) { return a.combined(b, "additionner deux matrices", 1.0); }
    friend Matrix operator-(const Matrix& a, const Matrix& b) { return a.combined(b, "soustraire deux matrices", -1.0); }

    // Un nombre ajouté à chaque élément, ou retranché : A + k, k + A, A - k, k - A.
    friend Matrix operator+(const Matrix& a, double k)
    {
        Matrix out = a;
        for (double& x : out.values_) x += k;
        return out;
    }
    friend Matrix operator+(double k, const Matrix& a) { return a + k; }
    friend Matrix operator-(const Matrix& a, double k) { return a + -k; }
    friend Matrix operator-(double k, const Matrix& a)
    {
        Matrix out = a;
        for (double& x : out.values_) x = k - x;
        return out;
    }

    friend Matrix operator-(const Matrix& a)
    {
        Matrix out = a;
        for (double& x : out.values_) x = -x;
        return out;
    }

    // Produit matriciel : la première a autant de colonnes que la seconde a de rangées.
    friend Matrix operator*(const Matrix& a, const Matrix& b)
    {
        if (a.cols_ != b.rows_) {
            throw Error(kDimension, "produit de matrices : " + algebra::shape_text(a.rows_, a.cols_) + " par " +
                                        algebra::shape_text(b.rows_, b.cols_) +
                                        " (la première doit avoir autant de colonnes que la seconde a de rangées)");
        }
        Matrix out = zeros(a.rows(), b.cols());   // r × 0 par 0 × c : r × c zéros
        for (std::size_t i = 0; i < a.rows_; ++i)
            for (std::size_t k = 0; k < a.cols_; ++k) {
                const double x = a.at(i, k);
                for (std::size_t j = 0; j < b.cols_; ++j) out.at(i, j) += x * b.at(k, j);
            }
        return out;
    }

    // Matrice fois vecteur : le vecteur a autant d'éléments que la matrice a de colonnes.
    friend Vector operator*(const Matrix& a, const Vector& v)
    {
        if (a.cols_ != v.size()) {
            throw Error(kDimension, "matrice fois vecteur : " + algebra::shape_text(a.rows_, a.cols_) + " par un vecteur de " +
                                        algebra::elements_text(v.size()) + " (le vecteur doit en avoir autant que la matrice a de colonnes)");
        }
        Vector out(a.rows_, 0.0);
        for (std::size_t i = 0; i < a.rows_; ++i)
            for (std::size_t k = 0; k < a.cols_; ++k) out[i] += a.at(i, k) * v[k];
        return out;
    }

    friend Matrix operator*(const Matrix& a, double k)
    {
        Matrix out = a;
        for (double& x : out.values_) x *= k;
        return out;
    }
    friend Matrix operator*(double k, const Matrix& a) { return a * k; }

    friend Matrix operator/(const Matrix& a, double k)
    {
        Matrix out = a;
        for (double& x : out.values_) x /= k;
        return out;
    }

private:
    std::size_t rows_ = 0;
    std::size_t cols_ = 0;
    std::vector<double> values_;   // rangée par rangée

    double& at(std::size_t i, std::size_t j) { return values_[i * cols_ + j]; }
    double at(std::size_t i, std::size_t j) const { return values_[i * cols_ + j]; }

    void swap_rows(std::size_t a, std::size_t b)
    {
        for (std::size_t k = 0; k < cols_; ++k) std::swap(at(a, k), at(b, k));
    }

    Error ragged(const char* what, std::size_t i, std::size_t length, const std::string& where = std::string()) const
    {
        return Error(kDimension, std::string(what) + " : les rangées de la matrice n'ont pas toutes la même longueur (la rangée " +
                                     algebra::count_text(i) + " a " + algebra::elements_text(length) + ", la rangée 0 en a " +
                                     algebra::count_text(cols_) + ")",
                     where);
    }

    void square(const char* what, const std::string& where) const
    {
        if (rows_ != cols_)
            throw Error(kDimension, std::string(what) + " : la matrice n'est pas carrée (" + algebra::shape_text(rows_, cols_) + ")", where);
    }

    Matrix combined(const Matrix& b, const char* what, double sign) const
    {
        if (rows_ != b.rows_ || cols_ != b.cols_) {
            throw Error(kDimension, std::string(what) + " : " + algebra::shape_text(rows_, cols_) + " et " +
                                        algebra::shape_text(b.rows_, b.cols_) + " (il faut les mêmes dimensions)");
        }
        Matrix out = *this;
        for (std::size_t k = 0; k < values_.size(); ++k) out.values_[k] += sign * b.values_[k];
        return out;
    }

    // Élimination de Gauss-Jordan avec recherche partielle du pivot : a (n × n) devient l'identité, et b
    // (n rangées) subit les mêmes opérations, devenant a⁻¹ · b. Faux si a est singulière : un pivot qui ne
    // dépasse pas n · ε fois le plus grand de ses coefficients, en valeur absolue (ou qui n'est pas un nombre).
    static bool gauss_jordan(Matrix a, Matrix& b)
    {
        const std::size_t n = a.rows_;
        double scale = 0;
        for (const double x : a.values_) scale = (std::max)(scale, std::fabs(x));
        const double tiny = static_cast<double>(n) * std::numeric_limits<double>::epsilon() * scale;
        for (std::size_t c = 0; c < n; ++c) {
            std::size_t pivot = c;
            for (std::size_t r = c + 1; r < n; ++r)
                if (std::fabs(a.at(r, c)) > std::fabs(a.at(pivot, c))) pivot = r;
            if (!(std::fabs(a.at(pivot, c)) > tiny)) return false;
            a.swap_rows(c, pivot);
            b.swap_rows(c, pivot);
            const double p = a.at(c, c);
            for (std::size_t k = 0; k < n; ++k) a.at(c, k) /= p;
            for (std::size_t k = 0; k < b.cols_; ++k) b.at(c, k) /= p;
            for (std::size_t r = 0; r < n; ++r) {
                const double f = a.at(r, c);
                if (r == c || f == 0) continue;
                for (std::size_t k = 0; k < n; ++k) a.at(r, k) -= f * a.at(c, k);
                for (std::size_t k = 0; k < b.cols_; ++k) b.at(r, k) -= f * b.at(c, k);
            }
        }
        return true;
    }
};

// Une matrice s'écrit comme un tableau de tableaux : [[1, 2], [3, 4]].
inline std::string to_string(const Matrix& a)
{
    return to_string(a.to_array());
}

}  // namespace flrt
