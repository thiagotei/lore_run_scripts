SRCS = $(wildcard *.c) 

#LOOPCOLLECTIONDIR = /home/tteixei2/loop_collections
HEADERFILEDIR = ../input

#TIMERDIR = $(LOOPCOLLECTIONDIR)/common
#DUMMYDIR = $(LOOPCOLLECTIONDIR)/common

TIMERDIR = /shared/common
LIBDIR = /shared/common
#
#DUMMYSRC = $(DUMMYDIR)/dummy.c
#DUMMYOBJ = $(DUMMYSRC:.c=.o)

STATICLIB = isolatedLoopUtility.a

override CFLAGS += -O3 -std=c99 -I$(TIMERDIR) -I$(HEADERFILEDIR) -I/usr/local/include -I/usr/include/x86_64-linux-gnu
LDFLAGS = -lcrypto -lssl -L$(LIBDIR) $(LIBDIR)/libisolatedLoopUtility.so $(LIBDIR)/libmsrapi.a -lm $(LIBDIR)/dummy.o

ifeq ($(CCFAMILY), gcc)
    VECFLAGS = -ftree-vectorize -ffast-math -funsafe-loop-optimizations -ftree-loop-if-convert-stores -march=native -mtune=native
    NOVECFLAGS = -fno-tree-vectorize -ffast-math -funsafe-loop-optimizations -march=native -mtune=native
    ASMFLAGS = -S -fverbose-asm
    SSEFLAGS = -mno-avx -mno-avx2
    AVXFLAGS = -mno-avx2
    AVX2FLAGS = 

    BASEFLAGS = -ftree-vectorize -ffast-math -funsafe-loop-optimizations -ftree-loop-if-convert-stores -march=native -mtune=native
    O3FLAGS = -march=native -mtune=native
else ifeq ($(CCFAMILY), icc)
    VECFLAGS = -restrict
    NOVECFLAGS = -no-vec -xHost -restrict
    ASMFLAGS = -S -fsource-asm
    SSEFLAGS = -msse4.2
    AVXFLAGS = -mavx
    AVX2FLAGS = -xHost

    BASEFLAGS = -restrict -xHost
    O3FLAGS = -xHost
else ifeq ($(CCFAMILY), clang)
    VECFLAGS = -fvectorize -fslp-vectorize -fslp-vectorize-aggressive -ffast-math -march=native -mtune=native
    NOVECFLAGS = -fno-vectorize -fno-slp-vectorize -ffast-math -march=native -mtune=native
    ASMFLAGS = -S -fverbose-asm
    SSEFLAGS = -mno-avx -mno-avx2
    AVXFLAGS = -mno-avx2
    AVX2FLAGS =

    BASEFLAGS = -fvectorize -fslp-vectorize -fslp-vectorize-aggressive -ffast-math -march=native -mtune=native
    O3FLAGS = -march=native -mtune=native
endif

VECFLAGS += $(VECTWEAK)

#all:vec
all: sse avx avx2 novec o3 base

#novec: $(DUMMYOBJ) $(SRCS:.c=.novec)
#novec: $(DUMMYOBJ) $(patsubst %_main.c,%.novec,$(SRCS))

#vec: $(DUMMYOBJ) $(SRCS:.c=.vec)
#vec: $(DUMMYOBJ) $(patsubst %_main.c,%.vec,$(SRCS))

#ovec: $(DUMMYOBJ) $(patsubst %_main.c,%.novec,$(SRCS))

#all: $(SRCS:.c=)

#.c:
#	$(CC) $(CFLAGS) $< $(DUMMYDIR)/dummy.c $(STATICLIB) -o $@ $(LDFLAGS)

#%.novec: %_main.c %_loop.c.preproc_ice.c
#	$(CC) $(CFLAGS) $(NOVECFLAGS)  $^ $(DUMMYOBJ) $(STATICLIB) -o $@ $(LDFLAGS)

#%.vec: %_main.c %_loop.c.preproc_ice.c
#	$(CC) $(CFLAGS) $(VECFLAGS)  $^ $(DUMMYOBJ) $(STATICLIB) -o $@ $(LDFLAGS)

%.novec: %_main.c %_loop.c.preproc_ice.c
	$(CC) $(CFLAGS) $(NOVECFLAGS)  $^ -o $@ $(LDFLAGS)

%.sse: %_main.c %_loop.c.preproc_ice.c
	$(CC) $(CFLAGS) $(VECFLAGS) $(SSEFLAGS) $^ -o $@ $(LDFLAGS)

%.avx: %_main.c %_loop.c.preproc_ice.c
	$(CC) $(CFLAGS) $(VECFLAGS) $(AVXFLAGS) $^ -o $@ $(LDFLAGS)

%.avx2: %_main.c %_loop.c.preproc_ice.c
	$(CC) $(CFLAGS) $(VECFLAGS) $(AVX2FLAGS) $^ -o $@ $(LDFLAGS)

%.o3: %_main.c %_loop.c.preproc_ice.c
	$(CC) $(CFLAGS) $(O3FLAGS) $^ -o $@ $(LDFLAGS)

%.base: %_main.c %_loop.c.preproc_ice.c
	$(CC) $(CFLAGS) $(BASEFLAGS) $^ -o $@ $(LDFLAGS)

clean:
	rm -f *.o *.sse *.avx *.avx2 *.novec *.o3 *.base

