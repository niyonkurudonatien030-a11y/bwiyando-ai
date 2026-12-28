% Wandbox needs the module to be called "prog" and to export main/0.
-module(prog).
-export([main/0]).

main() ->
    io:format("Muraho!~n"),
    Squares = [N * N || N <- lists:seq(1, 5)],
    [io:format("~p~n", [S]) || S <- Squares],
    io:format("Sum: ~p~n", [lists:sum(Squares)]).
