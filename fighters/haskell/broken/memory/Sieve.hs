module Sieve (sieve) where

import Control.Monad (forM_, unless)
import Data.Array.ST (newArray, readArray, runSTUArray, writeArray)
import Data.Array.Unboxed (assocs)
import Kit

sieve :: Word32 -> Int -> Word32
sieve seed n = chain [i | (i, False) <- assocs crossed]
  where
    top = n + fromIntegral (seed `mod` 1000)
    crossed = runSTUArray do
      marks <- newArray (2, top - 1) False
      forM_ [2 .. top] \i -> do
        known <- readArray marks i
        unless known (forM_ [i * i, i * i + i .. top] \k -> writeArray marks k True)
      pure marks
