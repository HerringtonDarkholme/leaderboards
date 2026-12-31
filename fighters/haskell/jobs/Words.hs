module Words (wordCount) where

import Data.HashMap.Strict qualified as Map
import Data.Text.Encoding (encodeUtf8)
import Kit

wordCount :: Word32 -> Int -> Word32
wordCount seed n = sum [fnv (encodeUtf8 w) * count * count | (w, count) <- Map.toList counts] .^. fromIntegral (Map.size counts)
  where
    counts = Map.fromListWith (+) [(w, 1) | w <- evalState (replicateM n word) seed]
