# The official image: GHC with its libraries compiled, and Cabal. There is nothing to do ahead of time.
FROM haskell:9-slim AS ghc-dev

# The program needs GMP for big integers. Debian has it already, because its own tools use it.
FROM debian:trixie-slim AS ghc-app
