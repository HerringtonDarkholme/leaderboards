module Route (route) where

import Control.Monad (foldM)
import Control.Monad.ST (ST)
import Data.Set (Set)
import Data.Set qualified as Set
import Data.Vector (Vector, (!))
import Data.Vector qualified as V
import Data.Vector.Unboxed qualified as U
import Data.Vector.Unboxed.Mutable (STVector)
import Data.Vector.Unboxed.Mutable qualified as M
import Kit

data Road = Road {to :: !Int, cost :: !Int}

-- | Dijkstra's algorithm. A set of pairs is the priority queue.
explore :: Vector [Road] -> STVector s Int -> Set (Int, Int) -> ST s ()
explore roads best queue = case Set.minView queue of
  Nothing -> pure ()
  Just ((far, at), rest) -> do
    known <- M.read best at
    if far > known then explore roads best rest else foldM (visit far) rest (roads ! at) >>= explore roads best
  where
    visit far left road = do
      let new = far + road.cost
      old <- M.read best road.to
      if new < old then Set.insert (new, road.to) left <$ M.write best road.to new else pure left

route :: Word32 -> Int -> Word32
route seed n = chain (U.toList distances)
  where
    road = Road <$> ((`mod` n) . fromIntegral <$> roll) <*> ((+ 1) <$> bits 8)
    place i = (++ [Road ((i + 1) `mod` n) 200]) <$> replicateM 4 road
    roads = V.fromList (evalState (traverse place [0 .. n - 1]) seed)
    distances = U.create do
      best <- M.replicate n maxBound
      M.write best 0 0
      explore roads best (Set.singleton (0, 0))
      pure best
