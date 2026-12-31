module Base64 (base64) where

import Data.ByteString.Base64 (decode, encode)
import Kit

base64 :: Word32 -> Int -> Word32
base64 seed n = if decode text == Right input then fnv text else 0
  where
    input = evalState (bytes n (fromIntegral <$> bits 8)) seed
    text = encode input
