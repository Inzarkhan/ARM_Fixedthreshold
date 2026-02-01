#include <stdio.h>

void matrix_multiply(double A[][3], double B[][3], double C[][3], int rows_A, int cols_A, int cols_B) {
    for (int i = 0; i < rows_A; i++) {
        for (int j = 0; j < cols_B; j++) {
            C[i][j] = 0.0;
            for (int k = 0; k < cols_A; k++) {
                C[i][j] += A[i][k] * B[k][j];
            }
        }
    }
}

int main() {
    double matrix_A[3][3] = {
        {1, 2, 3},
        {4, 5, 6},
        {7, 8, 9}
    };

    double matrix_B[3][3] = {
        {9, 8, 7},
        {6, 5, 4},
        {3, 2, 1}
    };

    int rows_A = 3;
    int cols_A = 3;
    int cols_B = 3;
    double result[3][3];

    matrix_multiply(matrix_A, matrix_B, result, rows_A, cols_A, cols_B);

    for (int i = 0; i < rows_A; i++) {
        for (int j = 0; j < cols_B; j++) {
            printf("%.2lf\t", result[i][j]);
        }
        printf("\n");
    }

    return 0;
}
