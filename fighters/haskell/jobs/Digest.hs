module Digest (digest) where

import Crypto.Hash.SHA256 (hash)
import Data.Binary (decode)
import Data.ByteString.Lazy qualified as L
import Kit

digest :: Word32 -> Int -> Int -> Word32
digest seed n rounds = decode (L.fromStrict (iterate hash (hash text) !! rounds))
  where
    text = evalState (bytes n (fromIntegral <$> bits 8)) seed
