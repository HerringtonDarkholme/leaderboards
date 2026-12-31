module Nbody (nbody) where

import Data.List (tails)
import Data.Vector.Strict (Vector)
import Data.Vector.Strict qualified as V
import Kit

data Vec = Vec !Double !Double !Double

data Body = Body {place :: !Vec, speed :: !Vec, mass :: !Double}

-- | The first plus so many times the second.
plus :: Vec -> Double -> Vec -> Vec
plus (Vec x y z) k (Vec p q r) = Vec (x + k * p) (y + k * q) (z + k * r)

square :: Vec -> Double
square (Vec x y z) = x * x + y * y + z * z

sun :: Double
sun = 4 * pi * pi

planet :: Double -> Dice Body
planet i = do
  offset <- bits 8
  let far = 3 * i + fromIntegral offset / 256
  pure (Body (Vec far 0 (far / 16)) (Vec 0 (sqrt (sun / far)) 0) (sun / (1000 * i)))

step :: Vector Body -> Vector Body
step bodies = V.map move bodies
  where
    move body = body {place = plus body.place 0.01 speed, speed}
      where
        speed = V.foldl' pull body.speed bodies
        pull v other
          | near == 0 = v
          | otherwise = plus v (other.mass * 0.01 / (near * sqrt near)) apart
          where
            apart = plus other.place (-1) body.place
            near = square apart

energy :: [Body] -> Double
energy bodies = sum [b.mass * square b.speed / 2 | b <- bodies] - sum bonds
  where
    bonds = [a.mass * b.mass / sqrt (square (plus a.place (-1) b.place)) | a : others <- tails bodies, b <- others]

nbody :: Word32 -> Int -> Word32
nbody seed steps = floor (abs (energy (V.toList end)) * 1e7 + 0.5)
  where
    planets = evalState (traverse planet [1 .. 4]) seed
    start = V.fromList (Body (Vec 0 0 0) (Vec 0 0 0) sun : planets)
    end = foldl' (\bodies _ -> step bodies) start [1 .. steps]
