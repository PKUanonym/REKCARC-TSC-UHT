./cache_checker -f ./test/selection_sort -c ../checkfiles/selection_sort.chk -l 5 --cache-size 4096 --block-size 16 -a 2 --replace-type LRU
./cache_checker -f ./test/merge_sort -c ../checkfiles/merge_sort.chk -l 5 --cache-size 4096 --block-size 16 -a 2 --replace-type LRU
./cache_checker -f ./test/ntt -c ../checkfiles/ntt.chk -l 5 --cache-size 4096 --block-size 16 -a 2 --replace-type LRU
./cache_checker -f ./test/matmul -c ../checkfiles/matmul.chk -l 5 --cache-size 4096 --block-size 16 -a 2 --replace-type LRU
