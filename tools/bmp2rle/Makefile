NATIVE_CC ?= gcc

ifeq ($(OS),Windows_NT)
TARGET := bmp2rle.exe
else
TARGET := bmp2rle
endif

.PHONY: all clean

all: $(TARGET)
	@echo > /dev/null

clean:
	@rm -f bmp2rle bmp2rle.exe

$(TARGET): bmp2rle.c
	@$(NATIVE_CC) -o $@ bmp2rle.c
