/* WD-1 : lit une tranche du grand fichier Wikidata (.json.bz2) SANS PERDRE NI DOUBLER une ligne.
   Un fichier bz2 est une suite de blocs indépendants, qui commencent à n'importe quel BIT. Règle : un bloc appartient à la tranche où se trouve son premier bit ; une ligne appartient à la tranche du bloc où elle commence.
   La tranche est lue avec un peu d'avance de chaque côté : le bloc d'avant dit si la première ligne est entière, les blocs d'après finissent la dernière.
   Preuve de continuité : chaque bloc est décodé par libbz2 comme un fichier à lui seul, fermé exactement là où commence le suivant ; il n'est accepté que si sa somme de contrôle est juste ET s'il finit à ce bit précis.
   Une marque de bloc trouvée par hasard dans les données fait échouer ce décodage : elle est alors écartée. Le rapport donne le premier et le dernier bit : la fin d'une tranche doit être le début de la suivante.
   Usage : decoupe FICHIER DEBUT_DU_FICHIER A B TOTAL RAPPORT.json > lignes      (octets ; tranche = [A, B[ ; FICHIER contient les octets à partir de DEBUT_DU_FICHIER) */
#include <bzlib.h>
#include <fcntl.h>
#include <omp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
typedef unsigned char o8; typedef uint64_t u64;
#define BLOC 0x314159265359ULL
#define FIN 0x177245385090ULL
#define SORTIE 47000000   /* un bloc de 900 000 octets peut en rendre bien plus : bzip2 résume les suites de caractères identiques (au pire 259 pour 5) */
static const o8 *F; static u64 N, BITS;
static u64 bits(u64 p, int n) { u64 v = 0; for (int i = 0; i < n; i++, p++) v = v << 1 | (p < BITS ? (F[p >> 3] >> (7 - (p & 7))) & 1 : 0); return v; }
typedef struct { u64 p; int fin; } Marque; static Marque *M; static size_t nM;
static void arret(const char *m, u64 a) { fprintf(stderr, "decoupe : %s (%llu)\n", m, (unsigned long long)a); exit(3); }
/* toutes les marques, à tous les bits */
static void marques(void) { int T = omp_get_max_threads(); Marque **L = calloc(T, sizeof *L); size_t *n = calloc(T, sizeof *n), *c = calloc(T, sizeof *c);
#pragma omp parallel num_threads(T)
  { int t = omp_get_thread_num(); u64 a = N / T * t, b = t == T - 1 ? N : N / T * (t + 1), r = 0; for (u64 i = a; i < a + 7 && i < N; i++) r = r << 8 | F[i];   /* 7 octets : 56 bits */
    for (u64 i = a; i + 6 < N && i < b; i++) { for (int d = 0; d < 8; d++) { u64 v = (r >> (8 - d)) & 0xFFFFFFFFFFFFULL; if (v == BLOC || v == FIN) { if (n[t] == c[t]) L[t] = realloc(L[t], (c[t] = c[t] * 2 + 1024) * sizeof(Marque)); L[t][n[t]++] = (Marque){ i * 8 + d, v == FIN }; } } if (i + 7 < N) r = (r << 8 | F[i + 7]) & 0xFFFFFFFFFFFFFFULL; else r = (r << 8) & 0xFFFFFFFFFFFFFFULL; } }
  for (int t = 0; t < T; t++) nM += n[t]; M = malloc((nM + 1) * sizeof *M); size_t k = 0; for (int t = 0; t < T; t++) { memcpy(M + k, L[t], n[t] * sizeof *M); k += n[t]; free(L[t]); }
  /* dernière marque possible dans les 6 derniers octets */ for (u64 p = N > 6 ? (N - 6) * 8 : 0; p + 48 <= BITS; p++) { u64 v = bits(p, 48); if ((v == BLOC || v == FIN) && (!nM || M[nM - 1].p < p)) { M = realloc(M, (nM + 2) * sizeof *M); M[nM++] = (Marque){ p, v == FIN }; } }
#ifdef ESSAI_FAUSSES   /* essai seulement : une fausse marque de bloc et une fausse fin au milieu de chaque bloc */
  Marque *X = malloc((nM * 3 + 1) * sizeof *X); size_t x = 0; for (size_t i = 0; i < nM; i++) { X[x++] = M[i]; u64 s = i + 1 < nM ? M[i + 1].p : BITS; if (!M[i].fin && s - M[i].p > 3000) { X[x++] = (Marque){ M[i].p + 1001, 0 }; X[x++] = (Marque){ M[i].p + 2002, 1 }; } } M = X; nM = x;
#endif
}
/* décode les bits [a, b[ : un bloc, et rien d'autre. Rend la taille, ou -1 */
static int decoder(u64 a, u64 b, o8 *out) { u64 nb = b - a; if (nb < 80 || nb > 9000000) return -1; size_t len = 4 + (nb + 80 + 7) / 8; o8 *e = calloc(len + 16, 1); memcpy(e, "BZh9", 4); u64 s = a >> 3; int d = a & 7; size_t n = (nb + 7) / 8; for (size_t i = 0; i < n; i++) { unsigned v = (F[s + i] << 8) | (s + i + 1 < N ? F[s + i + 1] : 0); e[4 + i] = (v >> (8 - d)) & 255; }
  u64 q = nb; e[4 + (q >> 3)] &= (o8)(0xFF00 >> (q & 7)); if (q & 7) memset(e + 4 + (q >> 3) + 1, 0, 14); else memset(e + 4 + (q >> 3), 0, 15); u64 crc = bits(a + 48, 32);
  for (int i = 0; i < 80; i++, q++) { u64 bit = i < 48 ? (FIN >> (47 - i)) & 1 : (crc >> (79 - i)) & 1; if (bit) e[4 + (q >> 3)] |= 128 >> (q & 7); }
  unsigned ol = SORTIE; int r = BZ2_bzBuffToBuffDecompress((char *)out, &ol, (char *)e, (unsigned)len, 0, 0); free(e); return r == BZ_OK ? (int)ol : -1; }
/* après une fin de flux en p : somme (32 bits), calage à l'octet, puis nouveau flux « BZh9 » ou fin du fichier. Rend le bit du bloc suivant, 0 = fin du fichier, ou UINT64_MAX si ce n'est pas une vraie fin */
static u64 suite(u64 p, int fichierFini) { u64 o = (p + 80 + 7) / 8; if (o == N && fichierFini) return 0; if (o + 10 > N || memcmp(F + o, "BZh", 3) || F[o + 3] < '1' || F[o + 3] > '9') return UINT64_MAX; return bits((o + 4) * 8, 48) == BLOC ? (o + 4) * 8 : UINT64_MAX; }
static size_t trouver(u64 p) { size_t a = 0, b = nM; while (a < b) { size_t m = (a + b) / 2; if (M[m].p < p) a = m + 1; else b = m; } return a; }
/* bloc commençant à la marque k : cherche la marque qui le ferme (une fausse marque est sautée, 8 au plus) */
static int bloc(size_t k, size_t *f, o8 *out) { for (size_t j = k + 1; j < nM && j <= k + 8; j++) { int n = decoder(M[k].p, M[j].p, out); if (n >= 0) { *f = j; return n; } } return -1; }
int main(int c, char **v) { if (c < 7) arret("arguments", c); int fd = open(v[1], O_RDONLY); struct stat st; if (fd < 0 || fstat(fd, &st)) arret("fichier illisible", 0); N = st.st_size; BITS = N * 8; u64 D = strtoull(v[2], 0, 10), A = strtoull(v[3], 0, 10), B = strtoull(v[4], 0, 10), T = strtoull(v[5], 0, 10); int fini = D + N == T;
  F = mmap(0, N, PROT_READ, MAP_PRIVATE, fd, 0); if (F == MAP_FAILED) arret("mmap", 0); if (D == 0 && memcmp(F, "BZh", 3)) arret("ce n'est pas un fichier bz2", 0); marques();
  u64 a = (A - D) * 8, b = (B - D) * 8; size_t k = trouver(a); while (k < nM && M[k].fin) k++; o8 *p0 = malloc(SORTIE); size_t f; int n = -1;
  /* premier bloc à nous : une vraie marque (son bloc se décode) */ while (k < nM && M[k].p < b && (M[k].fin || (n = bloc(k, &f, p0)) < 0)) k++; if (k >= nM || M[k].p >= b) arret("aucun bloc dans la tranche", A); u64 premier = M[k].p; int debutDeLigne = D == 0 && premier == 32;
  if (!debutDeLigne) { /* bloc d'avant : il finit par un retour à la ligne, ou non */ int ok = 0; for (size_t j = k; j-- > 0 && k - j < 24;) { if (M[j].fin) continue; size_t g; int m = bloc(j, &g, p0); if (m <= 0) continue; if (M[g].p == premier || (M[g].fin && suite(M[g].p, fini) == premier)) { debutDeLigne = p0[m - 1] == '\n'; ok = 1; } break; } if (!ok) arret("bloc d'avant illisible", premier); }
  /* lecture : par paquets, chaque bloc candidat décodé en parallèle, puis enchaîné dans l'ordre */
  int PAQ = omp_get_max_threads() * 16; o8 *tampon = malloc((size_t)PAQ * SORTIE); int *lon = malloc(PAQ * sizeof *lon); size_t *ferme = malloc(PAQ * sizeof *ferme), *qui = malloc(PAQ * sizeof *qui); u64 pos = premier, blocs = 0, fausses = 0, octets = 0, lignes = 0, finB = 0, apres = 0; int etat = debutDeLigne ? 1 : 0, dernier = '\n', termine = 0;   /* etat 0 : on saute la fin de la ligne d'avant */
  while (!termine) { size_t j = trouver(pos); if (j >= nM || M[j].p != pos) arret("suite introuvable", pos); int m = 0; for (size_t x = j; x < nM && m < PAQ; x++) if (!M[x].fin) qui[m++] = x; if (!m) arret("plus de bloc", pos);
#pragma omp parallel for schedule(dynamic, 1)
    for (int i = 0; i < m; i++) lon[i] = bloc(qui[i], &ferme[i], tampon + (size_t)i * SORTIE);
    for (int i = 0; i < m && !termine; i++) { if (M[qui[i]].p != pos) { if (M[qui[i]].p < pos) { fausses++; continue; } break; } if (lon[i] < 0) arret("bloc abîmé", pos); int nous = pos < b; if (!nous && !finB) finB = pos; if (!nous && (etat == 0 || dernier == '\n')) { termine = 1; break; }   /* etat 0 : aucune ligne ne commence chez nous (une seule très longue ligne) */
      const o8 *q = tampon + (size_t)i * SORTIE; size_t L = lon[i], deb = 0, stop = L; if (etat == 0) { const o8 *r = memchr(q, '\n', L); if (r) { deb = r - q + 1; etat = 1; } else deb = L; }
      if (nous) blocs++; else { apres++; const o8 *r = memchr(q + deb, '\n', L - deb); if (r) { stop = r - q + 1; termine = 1; } }
      if (stop > deb) { if (fwrite(q + deb, 1, stop - deb, stdout) != stop - deb) arret("écriture", pos); octets += stop - deb; for (const o8 *r = q + deb; (r = memchr(r, '\n', q + stop - r)); r++) lignes++; dernier = q[stop - 1]; }
      size_t g = ferme[i]; if (!M[g].fin) pos = M[g].p; else { u64 s = suite(M[g].p, fini); if (s == UINT64_MAX) arret("fin de flux anormale", M[g].p); if (!s) { if (!finB) finB = (T - D) * 8; termine = 1; if (dernier != '\n' && octets) { fputc('\n', stdout); lignes++; octets++; } } else pos = s; } } }
  if (fflush(stdout)) arret("écriture", 0); FILE *R = fopen(v[6], "w"); if (!R) arret("rapport", 0);
  fprintf(R, "{\"a\":%llu,\"b\":%llu,\"total\":%llu,\"premierBit\":%llu,\"bitSuivant\":%llu,\"blocs\":%llu,\"blocsApres\":%llu,\"faussesMarques\":%llu,\"octets\":%llu,\"lignes\":%llu,\"finDuFichier\":%s}\n", (unsigned long long)A, (unsigned long long)B, (unsigned long long)T, (unsigned long long)(premier + D * 8), (unsigned long long)(finB + D * 8), (unsigned long long)blocs, (unsigned long long)apres, (unsigned long long)fausses, (unsigned long long)octets, (unsigned long long)lignes, finB + D * 8 == T * 8 ? "true" : "false"); fclose(R); return 0; }
