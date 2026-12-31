module Bigint (bigint) where

import Data.ByteString.Char8 qualified as B
import Kit

bigint :: Word32 -> Int -> Int -> Word32
bigint seed n rounds = chain (evalState (replicateM rounds digits) seed)
  where
    number = product . map (toInteger . (.|. 1)) <$> replicateM n roll
    digits = (\a b -> fnv (B.pack (show (a * (b + 1))))) <$> number <*> number
