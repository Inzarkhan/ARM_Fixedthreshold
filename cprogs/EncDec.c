#include <stdio.h>
#include <string.h>

void encrypt(char *text, int shift) {
    for (int i = 0; i < strlen(text); i++) {
        if (text[i] >= 'a' && text[i] <= 'z') {
            text[i] = 'a' + (text[i] - 'a' + shift) % 26;
        } else if (text[i] >= 'A' && text[i] <= 'Z') {
            text[i] = 'A' + (text[i] - 'A' + shift) % 26;
        }
    }
}

void decrypt(char *text, int shift) {
    encrypt(text, 26 - shift); // Decrypting is just shifting in the opposite direction
}

int main() {
    char text[100];
    int shift;

    printf("Enter a message: ");
    fgets(text, sizeof(text), stdin);

    printf("Enter a shift value (1-25): ");
    scanf("%d", &shift);

    // Encrypt the message
    encrypt(text, shift);
    printf("Encrypted message: %s\n", text);

    // Decrypt the message
    decrypt(text, shift);
    printf("Decrypted message: %s\n", text);

    return 0;
}
