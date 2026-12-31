-- | The helpers, and what nearly every job needs besides them.
module Kit (module Kit, module Data.Bits, Word32, Word8, evalState, replicateM, runState) where

import Control.Monad (replicateM)
import Control.Monad.State.Strict (State, evalState, runState, state)
import Data.Bits
import Data.ByteString (ByteString)
import Data.ByteString qualified as B
import Data.Maybe (fromJust)
import Data.Text (Text)
import Data.Text.Encoding (decodeASCII)
import Data.Word (Word32, Word8)

type Dice = State Word32

roll :: Dice Word32
roll = state \x -> let next = x * 1664525 + 1013904223 in (next, next)

-- | Rolls once and keeps only the top bits.
bits :: Int -> Dice Int
bits n = (\x -> fromIntegral (x .>>. (32 - n))) <$> roll

word :: Dice Text
word = do
  more <- bits 2
  decodeASCII <$> bytes (3 + more) ((\x -> fromIntegral (97 + x .&. 15)) <$> bits 8)

-- | So many bytes, each worked out from the dice.
bytes :: Int -> Dice Word8 -> Dice ByteString
bytes n byte = state (fmap fromJust . B.unfoldrN n (Just . runState byte))

fnv :: ByteString -> Word32
fnv = B.foldl' (\h byte -> (h .^. fromIntegral byte) * 16777619) 2166136261

-- | Folds many numbers into one answer.
chain :: (Foldable f, Integral a) => f a -> Word32
chain = foldl' (\total x -> total * 31 + fromIntegral x) 0
{-# INLINE chain #-}
