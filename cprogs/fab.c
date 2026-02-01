#include <stdio.h>

// Function to generate the nth Fibonacci number
int fibonacci(int n) {
    if (n <= 0)
        return 0;
    else if (n == 1)
        return 1;
    else
        return fibonacci(n - 1) + fibonacci(n - 2);
}

// Function to encrypt a message using the Fibonacci sequence
void encrypt(char *message, int key) {
    int len = strlen(message);
    for (int i = 0; i < len; i++) {
        message[i] += fibonacci(key + i);
    }
}

// Function to decrypt an encrypted message using the Fibonacci sequence
void decrypt(char *message, int key) {
    int len = strlen(message);
    for (int i = 0; i < len; i++) {
        message[i] -= fibonacci(key + i);
    }
}

int main() {
    char message[100];
    int key;

    printf("Enter a message: ");
    fgets(message, sizeof(message), stdin);

    printf("Enter an encryption key: ");
    scanf("%d", &key);

    // Encrypt the message
    encrypt(message, key);
    printf("Encrypted message: %s\n", message);

    // Decrypt the message
    decrypt(message, key);
    printf("Decrypted message: %s\n", message);

    return 0;
}
