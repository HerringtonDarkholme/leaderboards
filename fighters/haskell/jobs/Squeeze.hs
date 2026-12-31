module Squeeze (squeeze) where

import Data.Array.Unboxed
import Data.ByteString (ByteString)
import Data.ByteString qualified as B
import Data.Map (Map)
import Data.Map qualified as Map
import Kit

data Tree = Leaf !Word8 | Node !Tree !Tree

plant :: ByteString -> Tree
plant text = merge 256 (Map.fromList [((count, fromIntegral byte), Leaf byte) | (byte, count) <- assocs counts, count > 0])
  where
    counts = accumArray (+) 0 (minBound, maxBound) [(byte, 1) | byte <- B.unpack text] :: UArray Word8 Int

-- | The two rarest become one, until a single tree is left.
merge :: Int -> Map (Int, Int) Tree -> Tree
merge made queue = case Map.toAscList queue of
  ((a, _), left) : ((b, _), right) : _ -> merge (made + 1) (Map.insert (a + b, made) (Node left right) (Map.drop 2 queue))
  trees -> foldr (const . snd) (error "nothing to pack") trees

codes :: Int -> Int -> Tree -> [(Word8, (Int, Int))]
codes code size = \case
  Leaf byte -> [(byte, (code, size))]
  Node left right -> codes (code * 2) (size + 1) left ++ codes (code * 2 + 1) (size + 1) right

pack :: Array Word8 (Int, Int) -> ByteString -> ByteString
pack table text = B.unfoldr step (0, 0, text)
  where
    step (hold, held, rest)
      | held >= 8 = Just (fromIntegral (hold .>>. (held - 8)), (hold .&. (bit (held - 8) - 1), held - 8, rest))
      | Just (byte, more) <- B.uncons rest, (code, size) <- table ! byte = step (hold .<<. size .|. code, held + size, more)
      | held > 0 = Just (fromIntegral (hold .<<. (8 - held)), (0, 0, rest))
      | otherwise = Nothing

unpack :: Tree -> Int -> ByteString -> ByteString
unpack tree total packed = B.unfoldr step 0
  where
    step at = if at < total then Just (walk tree at) else Nothing
    walk (Leaf byte) at = (byte, at)
    walk (Node left right) at = walk (if testBit (B.index packed (at .>>. 3)) (7 - at .&. 7) then right else left) (at + 1)

squeeze :: Word32 -> Int -> Word32
squeeze seed n = if unpack tree total packed == text then fnv packed .^. fromIntegral total else 0
  where
    text = evalState (bytes n ((\a b -> fromIntegral ((a .&. b) .>>. 28)) <$> roll <*> roll)) seed
    tree = plant text
    table = accumArray (const id) (0, 0) (minBound, maxBound) (codes 0 0 tree)
    packed = pack table text
    total = B.foldl' (\sum' byte -> sum' + snd (table ! byte)) 0 text
