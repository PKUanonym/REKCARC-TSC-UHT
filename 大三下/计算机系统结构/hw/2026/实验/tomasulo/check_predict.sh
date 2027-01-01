export CHECK=true

if ($CHECK) then
    ./checker -p -f ./test/selection_sort -c ../checkfiles/selection_sort.chk
    ./checker -p -f ./test/merge_sort -c ../checkfiles/merge_sort.chk
    ./checker -p -f ./test/ntt -c ../checkfiles/ntt.chk
    ./checker -p -f ./test/matmul -c ../checkfiles/matmul.chk
fi;
