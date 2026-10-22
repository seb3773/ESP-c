#include "esp_int.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint32_t rd_u32(const uint8_t *p)
{
	return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

int main(int argc, char **argv)
{
	FILE *f;
	long sz;
	uint8_t *arc;
	uint32_t dirpos;
	uint8_t *plain;
	size_t plen;
	EspBitReader br;
	EspHuffTree h1, h2;
	int a, dist, len;
	long tok = 0;
	long ntok_show = 30;
	size_t outpos = 0;

	if (argc < 2) {
		fprintf(stderr, "usage: %s <archive> [ntail]\n", argv[0]);
		return 1;
	}
	if (argc > 2)
		ntok_show = atol(argv[2]);

	f = fopen(argv[1], "rb");
	if (!f) { perror("open"); return 1; }
	fseek(f, 0, SEEK_END);
	sz = ftell(f);
	fseek(f, 0, SEEK_SET);
	arc = malloc(sz);
	if (fread(arc, 1, sz, f) != (size_t)sz) { return 1; }
	fclose(f);

	dirpos = rd_u32(arc + 6);
	plen = dirpos - 10;
	plain = malloc(plen);
	memcpy(plain, arc + 10, plen);
	esp_xor_gyik(plain, plen);

	esp_br_init(&br, plain, plen);
	(void)esp_getbits(&br, 1);
	if (esp_read_huff_table(&br, &h1, ESP_LIT_SYMS) != ESP_OK) { printf("lit table fail\n"); return 1; }
	if (esp_read_huff_table(&br, &h2, ESP_LEN_SYMS) != ESP_OK) { printf("len table fail\n"); return 1; }

	printf("payload bytes=%zu  bits after tables=%zu\n", plen, br.pos * 8 - br.bits);

	for (;;) {
		size_t bitpos = br.pos * 8 - br.bits;
		a = esp_get_huff(&br, &h1);
		if (a < 0x100) {
			printf("tok %ld  bit %zu  out %zu  LIT %02x\n", tok++, bitpos, outpos, a);
			outpos += 1;
			continue;
		}
		dist = a - 0x100;
		if (dist > 1) {
			int n = dist - 1;
			int extra;
			dist = 1 << n;
			extra = esp_getbits(&br, n);
			if (extra == 0x3fff) {
				a = esp_getbits(&br, 1);
				printf("tok %ld  bit %zu  out %zu  END marker is_last=%d (dist slot %d)\n", tok++, bitpos, outpos, a, dist);
				if (a == 0) {
					if (esp_read_huff_table(&br, &h1, ESP_LIT_SYMS) != ESP_OK) { printf("retable1 fail\n"); return 1; }
					if (esp_read_huff_table(&br, &h2, ESP_LEN_SYMS) != ESP_OK) { printf("retable2 fail\n"); return 1; }
					printf("  [NEWTABLE at bit %zu]\n", br.pos * 8 - br.bits);
					continue;
				}
				break;
			}
			dist |= extra;
		}
		dist += 1;
		len = 3 + esp_get_huff(&br, &h2);
		printf("tok %ld  bit %zu  out %zu  MATCH dist=%d len=%d\n", tok++, bitpos, outpos, dist, len);
		outpos += (size_t)len;
	}

	free(plain);
	free(arc);
	return 0;
}
